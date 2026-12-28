import re

from django.core import mail
from django.core.cache import cache

from dsp_accounts.django_app.models import User

from .helpers import AccountsCase

PW = "a long enough password"


def code_from_mail() -> str:
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)


class AccessRequestTests(AccountsCase):
    def setUp(self):
        cache.clear()
        self.owner = self.make_owner()
        self.admin = self.as_user(self.owner)

    def ask(self, email="new@person.test", name="Nia"):
        return self.post("/api/accounts/request-access/", {"email": email, "display_name": name, "password": PW})

    def verify(self, email="new@person.test"):
        return self.post("/api/accounts/verify-email/", {"email": email, "code": code_from_mail()})

    def test_the_whole_journey(self):
        r = self.ask()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["verify"])
        u = User.objects.get(email="new@person.test")
        self.assertTrue(u.access_requested and not u.is_active and not u.email_verified)
        # before the code: right password, but the email is not proved
        self.assertEqual(self.post("/api/accounts/login/", {"email": u.email, "password": PW}).json()["code"], "EMAIL_NOT_VERIFIED")
        self.assertEqual(self.verify().status_code, 200)
        # verified, still waiting: told so (only after the right password)
        waiting = self.post("/api/accounts/login/", {"email": u.email, "password": PW})
        self.assertEqual((waiting.status_code, waiting.json()["code"]), (403, "ACCESS_PENDING"))
        self.assertEqual(self.post("/api/accounts/login/", {"email": u.email, "password": "wrong password!!"}).json()["code"], "INVALID_CREDENTIALS")
        # the owner was emailed, and sees the request
        self.assertIn("asked for access", mail.outbox[-1].subject)
        rows = self.admin.get("/api/accounts/access-requests/", HTTP_X_DSP_CLIENT="t").json()["requests"]
        self.assertEqual([x["email"] for x in rows], ["new@person.test"])
        # not in the normal people list, and no session can be had yet
        listed = self.admin.get("/api/accounts/users/", HTTP_X_DSP_CLIENT="t").json()["users"]
        self.assertNotIn("new@person.test", [x["email"] for x in listed])
        # approve as manager
        r = self.admin.post(f"/api/accounts/access-requests/{u.id}/", {"action": "approve", "role": "manager"}, content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("approved", mail.outbox[-1].subject)
        ok = self.post("/api/accounts/login/", {"email": u.email, "password": PW})
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(ok.json()["user"]["role"], "manager")
        self.assertEqual(self.admin.get("/api/accounts/access-requests/", HTTP_X_DSP_CLIENT="t").json()["requests"], [])

    def test_declined_stays_closed_and_is_told_nothing(self):
        self.ask(); self.verify()
        u = User.objects.get(email="new@person.test")
        self.admin.post(f"/api/accounts/access-requests/{u.id}/", {"action": "decline"}, content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(self.post("/api/accounts/login/", {"email": u.email, "password": PW}).json()["code"], "INVALID_CREDENTIALS")
        u.refresh_from_db()
        self.assertFalse(u.is_active or u.access_requested)

    def test_an_unverified_request_is_not_in_the_owners_list_and_cannot_be_approved(self):
        self.ask()
        u = User.objects.get(email="new@person.test")
        self.assertEqual(self.admin.get("/api/accounts/access-requests/", HTTP_X_DSP_CLIENT="t").json()["requests"], [])
        r = self.admin.post(f"/api/accounts/access-requests/{u.id}/", {"action": "approve", "role": "admin"}, content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 404)

    def test_asking_with_an_email_already_used_gives_the_same_answer_and_sends_nothing(self):
        self.make("taken@shop.test", "manager")
        before = len(mail.outbox)
        r = self.ask("taken@shop.test")
        self.assertEqual((r.status_code, r.json()["verify"]), (201, True))
        self.assertEqual(len(mail.outbox), before)
        self.assertFalse(User.objects.get(email="taken@shop.test").access_requested)

    def test_a_cashier_or_stranger_cannot_decide(self):
        self.ask(); self.verify()
        u = User.objects.get(email="new@person.test")
        cashier = self.as_user(self.make("c@shop.test", "cashier"))
        for c in (cashier, self.client):
            r = c.post(f"/api/accounts/access-requests/{u.id}/", {"action": "approve", "role": "admin"}, content_type="application/json", HTTP_X_DSP_CLIENT="t")
            self.assertIn(r.status_code, (401, 403))
        self.assertIn(cashier.get("/api/accounts/access-requests/", HTTP_X_DSP_CLIENT="t").status_code, (401, 403))
        u.refresh_from_db()
        self.assertFalse(u.is_active)

    def test_only_manager_or_admin_and_plan_limits_apply(self):
        self.ask(); self.verify()
        u = User.objects.get(email="new@person.test")
        r = self.admin.post(f"/api/accounts/access-requests/{u.id}/", {"action": "approve", "role": "cashier"}, content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 400)

    def test_weak_password_bad_email_and_no_owner(self):
        self.assertEqual(self.post("/api/accounts/request-access/", {"email": "a@b.test", "display_name": "A", "password": "short"}).status_code, 400)
        self.assertEqual(self.post("/api/accounts/request-access/", {"email": "nonsense", "display_name": "A", "password": PW}).status_code, 400)
        User.objects.all().delete()
        self.assertEqual(self.ask().json()["code"], "NO_OWNER")

    def test_asking_again_before_verifying_replaces_the_request(self):
        self.ask(name="First")
        self.ask(name="Second")
        self.assertEqual(User.objects.filter(email="new@person.test").count(), 1)
        self.assertEqual(User.objects.get(email="new@person.test").display_name, "Second")

    def test_requests_are_rate_limited(self):
        for i in range(10):
            self.ask(f"p{i}@x.test")
        self.assertEqual(self.ask("p11@x.test").status_code, 429)
