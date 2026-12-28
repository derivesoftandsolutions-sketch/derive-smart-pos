"""Changing the sign-in email: your own (needs the password) and other people's (admin)."""
import json

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import Session, User
from dsp_audit.django_app.models import AuditEntry

from .helpers import OWNER_PW, AccountsCase


class OwnEmailTests(AccountsCase):
    def setUp(self):
        self.owner = self.make_owner()
        self.mona = self.make("mona@shop.test", "manager")
        self.me = self.as_user(self.mona)

    def change(self, password, email, client=None):
        return (client or self.me).post("/api/accounts/email/", data=json.dumps({"password": password, "email": email}),
                                        content_type="application/json", HTTP_X_DSP_CLIENT="t")

    def test_right_password_changes_it_and_the_new_email_signs_in_the_old_does_not(self):
        r = self.change("Sup3r secret pw", "Mona.New@Shop.Test")
        self.assertEqual((r.status_code, r.json()["user"]["email"]), (200, "mona.new@shop.test"))
        self.assertEqual(self.login_client("mona.new@shop.test", "Sup3r secret pw")[1].status_code, 200)
        self.assertEqual(self.login_client("mona@shop.test", "Sup3r secret pw")[1].status_code, 401)

    def test_the_open_session_stays_and_other_data_is_untouched(self):
        before = User.objects.get(pk=self.mona.pk)
        self.change("Sup3r secret pw", "mona2@shop.test")
        self.assertEqual(self.me.get("/api/accounts/session/").json()["user"]["email"], "mona2@shop.test")
        after = User.objects.get(pk=self.mona.pk)
        self.assertEqual((after.role, after.password_hash, after.display_name), (before.role, before.password_hash, before.display_name))

    def test_wrong_password_is_refused_and_counts_towards_the_lock(self):
        for _ in range(4):
            self.assertEqual(self.change("wrong-wrong", "mona2@shop.test").status_code, 401)
        self.assertEqual(User.objects.get(pk=self.mona.pk).email, "mona@shop.test")
        self.assertEqual(self.change("wrong-wrong", "mona2@shop.test").status_code, 401)  # fifth: locks
        self.assertEqual(self.change("Sup3r secret pw", "mona2@shop.test").status_code, 423)
        self.assertEqual(self.login_client("mona@shop.test", "Sup3r secret pw")[1].status_code, 423)
        self.assertEqual(User.objects.get(pk=self.mona.pk).email, "mona@shop.test")

    def test_taken_invalid_and_same_emails_are_refused(self):
        self.assertEqual(self.change("Sup3r secret pw", "OWNER@shop.test").status_code, 409)
        for bad in ("not-an-email", "", "a@b", "x" * 300 + "@a.com", "mona@shop.test"):
            self.assertEqual(self.change("Sup3r secret pw", bad).status_code, 400, bad)
        self.assertEqual(User.objects.get(pk=self.mona.pk).email, "mona@shop.test")

    def test_a_pin_only_cashier_cannot_do_it_herself(self):
        ravi = self.make("ravi@shop.test", "cashier", password="", pin="4826")
        r = self.change("anything", "ravi2@shop.test", client=self.as_user(ravi))
        self.assertEqual((r.status_code, r.json()["code"]), (400, "NO_PASSWORD"))

    def test_needs_a_signed_in_person_and_the_app_header(self):
        from django.test import Client
        body = json.dumps({"password": "Sup3r secret pw", "email": "x@shop.test"})
        self.assertEqual(Client().post("/api/accounts/email/", data=body, content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code, 401)
        self.assertEqual(self.me.post("/api/accounts/email/", data=body, content_type="application/json").status_code, 403)
        self.assertEqual(self.me.get("/api/accounts/email/").status_code, 405)

    def test_the_owner_can_change_their_own(self):
        r = self.change(OWNER_PW, "boss@shop.test", client=self.as_user(self.owner))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.get(is_owner=True).is_owner)

    def test_audit_records_old_and_new_and_failures_but_no_password(self):
        self.change("wrong-wrong", "m2@shop.test")
        self.change("Sup3r secret pw", "m2@shop.test")
        actions = list(AuditEntry.objects.values_list("action", flat=True))
        self.assertIn("auth.email_change_failed", actions)
        entry = AuditEntry.objects.filter(action="user.email_changed").get()
        self.assertEqual((entry.detail["old"], entry.detail["new"]), ("mona@shop.test", "m2@shop.test"))
        text = json.dumps(list(AuditEntry.objects.values_list("action", "detail")))
        self.assertNotIn("Sup3r secret pw", text)
        self.assertNotIn("wrong-wrong", text)


class AdminChangesEmailTests(AccountsCase):
    def setUp(self):
        self.owner = self.make_owner()
        self.admin = self.as_user(self.owner)
        self.ravi = self.make("ravi@shop.test", "cashier", pin="4826")

    def patch_user(self, user, body, client=None):
        return (client or self.admin).patch(f"/api/accounts/users/{user.id}/", data=json.dumps(body),
                                            content_type="application/json", HTTP_X_DSP_CLIENT="t")

    def test_admin_changes_a_cashiers_email_and_it_is_audited(self):
        r = self.patch_user(self.ravi, {"email": "Ravi.K@Shop.Test"})
        self.assertEqual((r.status_code, r.json()["user"]["email"]), (200, "ravi.k@shop.test"))
        entry = AuditEntry.objects.filter(action="user.email_changed").get()
        self.assertEqual((entry.actor_name, entry.detail), ("owner@shop.test", {"old": "ravi@shop.test", "new": "ravi.k@shop.test"}))
        self.assertFalse(AuditEntry.objects.filter(action="user.updated").exists())  # an email alone is not also "updated"

    def test_the_cashiers_session_and_pin_survive(self):
        cashier = self.as_user(self.ravi)
        self.patch_user(self.ravi, {"email": "ravi.k@shop.test"})
        self.assertEqual(cashier.get("/api/accounts/session/").json()["user"]["email"], "ravi.k@shop.test")
        c = __import__("django.test", fromlist=["Client"]).Client()
        r = c.post("/api/accounts/login/", data=json.dumps({"email": "ravi.k@shop.test", "mode": "pin", "pin": "4826"}),
                   content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 200)

    def test_taken_or_invalid_changes_nothing_not_even_the_other_fields(self):
        self.make("other@shop.test", "manager")
        r = self.patch_user(self.ravi, {"email": "other@shop.test", "display_name": "Changed"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.patch_user(self.ravi, {"email": "nope", "display_name": "Changed"}).status_code, 400)
        fresh = User.objects.get(pk=self.ravi.pk)
        self.assertEqual((fresh.email, fresh.display_name), ("ravi@shop.test", "Ravi@Shop.Test"))

    def test_a_bad_role_change_does_not_leave_the_email_changed(self):
        r = self.patch_user(self.ravi, {"email": "ravi.k@shop.test", "role": "wizard"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(User.objects.get(pk=self.ravi.pk).email, "ravi@shop.test")

    def test_nobody_changes_their_own_email_this_way_and_only_the_owner_can_touch_the_owners(self):
        boss2 = self.make("boss2@shop.test", "admin")
        second = self.as_user(boss2)
        self.assertEqual(self.patch_user(boss2, {"email": "b@shop.test"}, client=second).status_code, 400)  # self: use the Account screen
        self.assertEqual(self.patch_user(self.owner, {"email": "o@shop.test"}, client=second).status_code, 400)  # the owner's
        self.assertEqual(self.patch_user(self.owner, {"email": "o@shop.test"}).status_code, 400)  # even the owner, here
        self.assertEqual(User.objects.get(is_owner=True).email, "owner@shop.test")

    def test_a_cashier_cannot_change_anyones_email(self):
        cashier = self.as_user(self.ravi)
        self.assertEqual(self.patch_user(self.owner, {"email": "x@shop.test"}, client=cashier).status_code, 403)
