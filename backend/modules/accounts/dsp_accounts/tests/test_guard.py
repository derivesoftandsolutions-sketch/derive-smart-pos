import json

from django.test import Client, override_settings

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import User
from dsp_audit.django_app.models import AuditEntry

from .helpers import AccountsCase

# role x route: True = allowed. The "unruled" route has no rule at all, so nobody may use it.
MATRIX = {
    "/api/demo/open/":     {"anon": True,  "cashier": True,  "cashier+cancel": True,  "manager": True,  "admin": True},
    "/api/demo/anyone/":   {"anon": False, "cashier": True,  "cashier+cancel": True,  "manager": True,  "admin": True},
    "/api/demo/sell/":     {"anon": False, "cashier": True,  "cashier+cancel": True,  "manager": True,  "admin": True},
    "/api/demo/cancel/":   {"anon": False, "cashier": False, "cashier+cancel": True,  "manager": True,  "admin": True},
    "/api/demo/settings/": {"anon": False, "cashier": False, "cashier+cancel": False, "manager": False, "admin": True},
    "/api/accounts/users/": {"anon": False, "cashier": False, "cashier+cancel": False, "manager": False, "admin": True},
    "/api/demo/unruled/":  {"anon": False, "cashier": False, "cashier+cancel": False, "manager": False, "admin": False},
}


class RoleMatrixTests(AccountsCase):
    def setUp(self):
        self.make_owner()
        self.clients = {
            "anon": Client(),
            "cashier": self.as_user(self.make("cash1@shop.test", "cashier")),
            "cashier+cancel": self.as_user(self.make("cash2@shop.test", "cashier", can_cancel_bill=True)),
            "manager": self.as_user(self.make("mgr1@shop.test", "manager")),
            "admin": self.as_user(User.objects.get(is_owner=True)),
        }

    def test_every_role_on_every_route(self):
        for path, expect in MATRIX.items():
            for who, allowed in expect.items():
                r = self.clients[who].get(path, HTTP_X_DSP_CLIENT="t")
                got = r.status_code not in (401, 403)
                self.assertEqual(got, allowed, f"{who} GET {path} -> {r.status_code}")

    def test_refusals_say_why(self):
        self.assertEqual(self.clients["anon"].get("/api/demo/sell/").json()["code"], "LOGIN_REQUIRED")
        self.assertEqual(self.clients["cashier"].get("/api/demo/settings/").json()["code"], "FORBIDDEN")
        self.assertEqual(self.clients["admin"].get("/api/demo/unruled/").json()["code"], "FORBIDDEN")

    def test_denials_are_written_to_the_audit_log(self):
        self.clients["cashier"].get("/api/demo/settings/")
        self.clients["admin"].get("/api/demo/unruled/")
        denied = [e for e in AuditEntry.objects.filter(action="auth.denied")]
        self.assertEqual({d.detail["needs"] for d in denied}, {"settings.manage", "no rule for this route"})
        self.assertEqual({d.actor_name for d in denied}, {"cash1@shop.test", "owner@shop.test"})


class GuardTests(AccountsCase):
    def setUp(self):
        self.owner = self.make_owner()
        self.admin = self.as_user(self.owner)

    def test_an_unsafe_call_needs_the_app_header(self):
        self.assertEqual(self.admin.post("/api/demo/sell/", content_type="application/json").status_code, 403)
        r = self.admin.post("/api/demo/sell/", content_type="application/json")
        self.assertEqual(r.json()["code"], "CLIENT_HEADER_MISSING")
        self.assertEqual(self.admin.post("/api/demo/sell/", content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code, 200)

    def test_login_itself_needs_the_header_too(self):
        r = Client().post("/api/accounts/login/", data=json.dumps({"email": "owner@shop.test", "password": "x"}),
                          content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_safe_calls_do_not_need_the_header(self):
        self.assertEqual(self.admin.get("/api/demo/sell/").status_code, 200)

    def test_a_bearer_token_works_without_the_header(self):
        raw, _ = service.start_session(self.owner)
        r = Client().post("/api/demo/sell/", content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {raw}")
        self.assertEqual(r.status_code, 200)
        r = Client().post("/api/demo/sell/", content_type="application/json", HTTP_AUTHORIZATION="Bearer wrong")
        self.assertEqual(r.status_code, 401)

    def test_odd_paths_are_refused_before_routing(self):
        for path in ("/api/demo/open/../settings/", "/api//demo/open/", "/api/demo/./open/"):
            self.assertEqual(self.admin.get(path).status_code, 400, path)

    def test_the_web_page_itself_stays_public(self):
        self.assertNotEqual(Client().get("/some-page/").status_code, 401)

    @override_settings(ACCOUNTS_ENFORCE=False)
    def test_enforcement_can_be_switched_off_for_development_but_users_are_still_read(self):
        self.assertEqual(Client().get("/api/demo/unruled/").status_code, 200)
        self.assertEqual(self.admin.get("/api/demo/open/").json()["user"], "owner@shop.test")

    def test_first_password_must_be_changed_before_anything_else(self):
        self.make("newbie@shop.test", "cashier", must_change=True)
        c, r = self.login_client("newbie@shop.test", "Sup3r secret pw")
        self.assertTrue(r.json()["user"]["must_change_password"])
        refused = c.get("/api/demo/sell/")
        self.assertEqual((refused.status_code, refused.json()["code"]), (403, "PASSWORD_CHANGE_REQUIRED"))
        self.assertEqual(c.get("/api/accounts/session/").status_code, 200)
        ok = c.post("/api/accounts/password/", data=json.dumps({"current": "Sup3r secret pw", "new": "Brand new pass 77"}),
                    content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(c.get("/api/demo/sell/").status_code, 200)

    def test_no_hash_or_secret_is_ever_returned_by_the_api(self):
        self.make("ravi@shop.test", "cashier", pin="4826")
        text = json.dumps([self.admin.get("/api/accounts/users/").json(), self.admin.get("/api/accounts/session/").json()])
        for bad in ("hash", "md5$", "pbkdf2", "4826", "Sup3r secret pw"):
            self.assertNotIn(bad, text)
