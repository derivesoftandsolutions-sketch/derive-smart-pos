import json
from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import Session, User
from dsp_audit.django_app.models import AuditEntry

from .helpers import OWNER_PW, AccountsCase


class SetupTests(AccountsCase):
    def test_fresh_shop_asks_for_the_owner(self):
        body = self.get("/api/accounts/session/").json()
        self.assertTrue(body["needs_setup"])
        self.assertIsNone(body["user"])
        self.assertTrue(body["auth_enforced"])

    def test_setup_creates_an_admin_owner_and_signs_in(self):
        r = self.post("/api/accounts/setup/", {"email": "Owner@Shop.test", "display_name": "Sharma", "password": OWNER_PW})
        self.assertEqual(r.status_code, 201)
        user = r.json()["user"]
        self.assertEqual((user["email"], user["role"], user["is_owner"]), ("owner@shop.test", "admin", True))
        cookie = r.cookies["dsp_session"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Strict")
        me = self.get("/api/accounts/session/").json()
        self.assertEqual(me["user"]["email"], "owner@shop.test")
        self.assertFalse(me["needs_setup"])

    def test_setup_works_only_once(self):
        self.make_owner()
        r = self.post("/api/accounts/setup/", {"email": "thief@shop.test", "display_name": "x", "password": OWNER_PW})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "SETUP_DONE"))
        self.assertEqual(User.objects.count(), 1)

    def test_a_second_owner_cannot_exist_even_if_two_setups_race(self):
        from django.db import IntegrityError, transaction
        self.make_owner()
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create(email="second@shop.test", display_name="x", role="admin", is_owner=True)

    def test_weak_input_is_refused(self):
        for body in ({"email": "a", "password": OWNER_PW}, {"email": "owner@shop.test", "password": "short"},
                     {"email": "owner@shop.test", "password": "password123"}, {"email": "owner@shop.test", "password": "owner@shop.test"}):
            self.assertEqual(self.post("/api/accounts/setup/", body).status_code, 400, body)
        self.assertEqual(User.objects.count(), 0)

    def test_session_token_is_stored_only_as_a_hash(self):
        r = self.post("/api/accounts/setup/", {"email": "owner@shop.test", "display_name": "o", "password": OWNER_PW})
        raw = r.cookies["dsp_session"].value
        self.assertNotIn(raw, [s.token_hash for s in Session.objects.all()])
        self.assertEqual(len(Session.objects.get().token_hash), 64)


class LoginTests(AccountsCase):
    def setUp(self):
        self.owner = self.make_owner()

    def test_right_password_signs_in(self):
        c, r = self.login_client("owner@shop.test", OWNER_PW)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get("/api/accounts/session/").json()["user"]["email"], "owner@shop.test")

    def test_wrong_password_and_unknown_user_look_the_same(self):
        a = self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": "nope-nope-nope"})
        b = self.post("/api/accounts/login/", {"email": "nobody@shop.test", "password": "nope-nope-nope"})
        self.assertEqual((a.status_code, b.status_code), (401, 401))
        self.assertEqual(a.json(), b.json())

    def test_five_wrong_tries_lock_the_account_even_for_the_right_password(self):
        for _ in range(5):
            self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": "wrong-wrong"})
        r = self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": OWNER_PW})
        self.assertEqual((r.status_code, r.json()["code"]), (423, "LOCKED"))

    def test_the_lock_ends_by_itself_and_the_admin_can_end_it(self):
        for _ in range(5):
            self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": "wrong-wrong"})
        User.objects.filter(pk=self.owner.pk).update(locked_until=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": OWNER_PW}).status_code, 200)
        cashier = self.make("ravi@shop.test", "cashier")
        for _ in range(5):
            self.post("/api/accounts/login/", {"email": "ravi@shop.test", "password": "wrong-wrong"})
        self.assertTrue(User.objects.get(pk=cashier.pk).locked_until)
        admin = self.as_user(self.owner)
        self.assertEqual(admin.post(f"/api/accounts/users/{cashier.id}/unlock/", content_type="application/json",
                                    HTTP_X_DSP_CLIENT="t").status_code, 200)
        self.assertEqual(self.login_client("ravi@shop.test", "Sup3r secret pw")[1].status_code, 200)

    def test_a_good_login_resets_the_wrong_try_counter(self):
        for _ in range(4):
            self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": "wrong-wrong"})
        self.assertEqual(self.login_client("owner@shop.test", OWNER_PW)[1].status_code, 200)
        for _ in range(4):
            self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": "wrong-wrong"})
        self.assertEqual(self.login_client("owner@shop.test", OWNER_PW)[1].status_code, 200)

    def test_logout_kills_the_session_on_the_server(self):
        c, _ = self.login_client("owner@shop.test", OWNER_PW)
        raw = c.cookies["dsp_session"].value
        self.assertEqual(c.post("/api/accounts/logout/", content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code, 200)
        from django.test import Client
        stolen = Client()
        stolen.cookies["dsp_session"] = raw  # a copy of the old cookie
        self.assertEqual(stolen.get("/api/demo/anyone/").status_code, 401)

    def test_expired_session_is_refused(self):
        c, _ = self.login_client("owner@shop.test", OWNER_PW)
        Session.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(c.get("/api/demo/anyone/").status_code, 401)

    @override_settings(ACCOUNTS_IDLE_MINUTES=30)
    def test_idle_timeout_when_switched_on(self):
        c, _ = self.login_client("owner@shop.test", OWNER_PW)
        self.assertEqual(c.get("/api/demo/anyone/").status_code, 200)
        Session.objects.update(last_seen_at=timezone.now() - timedelta(minutes=31))
        self.assertEqual(c.get("/api/demo/anyone/").status_code, 401)

    def test_disabled_account_cannot_sign_in_and_its_sessions_die(self):
        cashier = self.make("ravi@shop.test", "cashier")
        c, _ = self.login_client("ravi@shop.test", "Sup3r secret pw")
        self.assertEqual(c.get("/api/demo/sell/").status_code, 200)
        service.update_user(self.owner, cashier, is_active=False)
        self.assertEqual(c.get("/api/demo/sell/").status_code, 401)
        self.assertEqual(self.login_client("ravi@shop.test", "Sup3r secret pw")[1].status_code, 401)

    def test_pin_sign_in_is_for_cashiers_only(self):
        self.make("ravi@shop.test", "cashier", password="", pin="4826")
        self.make("mona@shop.test", "manager")
        r = self.post("/api/accounts/login/", {"email": "ravi@shop.test", "mode": "pin", "pin": "4826"})
        self.assertEqual(r.status_code, 200)
        manager_pin = service.reset_credentials  # a manager can never be given a PIN
        with self.assertRaises(service.AccountsError):
            manager_pin(self.owner, User.objects.get(email="mona@shop.test"), pin="4826")
        self.assertEqual(self.post("/api/accounts/login/", {"email": "mona@shop.test", "mode": "pin", "pin": "4826"}).status_code, 401)
        self.assertEqual(self.post("/api/accounts/login/", {"email": "ravi@shop.test", "mode": "pin", "pin": "0000"}).status_code, 401)

    def test_a_pin_planted_on_a_non_cashier_still_cannot_sign_in(self):
        from django.contrib.auth.hashers import make_password
        manager = self.make("mona@shop.test", "manager")
        User.objects.filter(pk=manager.pk).update(pin_hash=make_password("4826"))  # e.g. left over from older data
        self.assertEqual(self.post("/api/accounts/login/", {"email": "mona@shop.test", "mode": "pin", "pin": "4826"}).status_code, 401)

    def test_an_unknown_email_still_costs_a_password_hash(self):
        from unittest import mock
        with mock.patch("dsp_accounts.django_app.service._check_hash") as spy:
            self.post("/api/accounts/login/", {"email": "nobody-here@shop.test", "password": "whatever-it-is"})
        self.assertEqual(spy.call_count, 1)

    def test_a_pin_does_not_work_as_a_password_and_the_reverse(self):
        self.make("ravi@shop.test", "cashier", password="Sup3r secret pw", pin="4826")
        self.assertEqual(self.post("/api/accounts/login/", {"email": "ravi@shop.test", "password": "4826"}).status_code, 401)
        self.assertEqual(self.post("/api/accounts/login/", {"email": "ravi@shop.test", "mode": "pin", "pin": "Sup3r secret pw"}).status_code, 401)

    def test_pin_guessing_locks_too(self):
        self.make("ravi@shop.test", "cashier", password="", pin="4826")
        for guess in ("1357", "2468", "9753", "8642", "1928"):
            self.post("/api/accounts/login/", {"email": "ravi@shop.test", "mode": "pin", "pin": guess})
        r = self.post("/api/accounts/login/", {"email": "ravi@shop.test", "mode": "pin", "pin": "4826"})
        self.assertEqual(r.status_code, 423)

    def test_audit_trail_has_the_events_and_no_secrets(self):
        self.post("/api/accounts/login/", {"email": "owner@shop.test", "password": "wrong-wrong-1"})
        self.login_client("owner@shop.test", OWNER_PW)
        self.make("ravi@shop.test", "cashier", password="", pin="4826")
        self.post("/api/accounts/login/", {"email": "ravi@shop.test", "mode": "pin", "pin": "4826"})
        actions = [e.action for e in AuditEntry.objects.all()]
        for expected in ("auth.login_failed", "auth.login", "user.created"):
            self.assertIn(expected, actions)
        dump = json.dumps([[e.action, e.actor_name, e.detail] for e in AuditEntry.objects.all()])
        for secret in (OWNER_PW, "wrong-wrong-1", "4826", "Sup3r secret pw", "pbkdf2", "md5$"):
            self.assertNotIn(secret, dump)

    def test_the_typed_name_of_an_unknown_user_is_not_logged(self):
        self.post("/api/accounts/login/", {"email": "my-real-password-oops", "password": "x"})
        self.assertNotIn("my-real-password-oops", json.dumps([[e.action, e.actor_name, e.detail] for e in AuditEntry.objects.all()]))
