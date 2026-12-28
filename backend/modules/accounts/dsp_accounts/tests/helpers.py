import json

from django.test import TestCase, override_settings

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import User

ROUTES = [
    ("/api/accounts/session", "GET", "@public"),
    ("/api/accounts/setup", "POST", "@public"),
    ("/api/accounts/login", "POST", "@public"),
    ("/api/accounts/request-access", "POST", "@public"),
    ("/api/accounts/verify-email", "POST", "@public"),
    ("/api/accounts/resend", "POST", "@public"),
    ("/api/accounts/forgot", "POST", "@public"),
    ("/api/accounts/reset", "POST", "@public"),
    ("/api/accounts/dev-login", "POST", "@public"),
    ("/api/accounts/users", "*", "users.manage"),
    ("/api/accounts/cashiers", "*", "users.manage"),
    ("/api/accounts/access-requests", "*", "users.manage"),
    ("/api/accounts", "*", "@authenticated"),
    ("/api/demo/open", "GET", "@public"),
    ("/api/demo/anyone", "*", "@authenticated"),
    ("/api/demo/sell", "*", "pos.use"),
    ("/api/demo/cancel", "*", "bills.cancel"),
    ("/api/demo/settings", "*", "settings.manage"),
]
OWNER_PW = "correct horse battery"


def shop_domain():
    return "RS"


def cashier_limit():
    return {"cashier": 1}


BASE = dict(
    ROOT_URLCONF="dsp_accounts.tests.urls",
    MIDDLEWARE=["dsp_accounts.django_app.middleware.AccountsMiddleware"],
    ACCOUNTS_ENFORCE=True, ACCOUNTS_ROUTES=ROUTES, ACCOUNTS_VERIFY_OWNER_EMAIL=False,
    ACCOUNTS_AUDIT_SINK="dsp_audit.django_app.sink.record", ACCOUNTS_LOGIN_DOMAIN="dsp_accounts.tests.helpers.shop_domain",
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],  # fast; the real hasher is PBKDF2
)


@override_settings(**BASE)
class AccountsCase(TestCase):
    def call(self, method, path, body=None, header=True, **extra):
        if header:
            extra.setdefault("HTTP_X_DSP_CLIENT", "test")
        data = json.dumps(body) if body is not None else None
        return getattr(self.client, method)(path, data=data, content_type="application/json", **extra)

    def post(self, path, body=None, **kw):
        return self.call("post", path, body or {}, **kw)

    def get(self, path, **kw):
        return self.call("get", path, **kw)

    def patch(self, path, body, **kw):
        return self.call("patch", path, body, **kw)

    def as_user(self, user):
        """A client signed in as `user` (new client, own cookie)."""
        from django.test import Client
        raw, _ = service.start_session(user)
        c = Client()
        c.cookies["dsp_session"] = raw
        return c

    def make_owner(self):
        return service.create_owner("owner@shop.test", "The Owner", OWNER_PW)

    def make(self, email, role, password="Sup3r secret pw", pin="", must_change=False, **kw):
        owner = User.objects.filter(is_owner=True).first() or self.make_owner()
        user = service.create_user(owner, email=email, display_name=email.title(), role=role,
                                   password=password, pin=pin, **kw)
        if not must_change:  # most tests are not about the forced first-time password change
            User.objects.filter(pk=user.pk).update(must_change_password=False)
            user.refresh_from_db()
        return user

    def login_client(self, email, password):
        from django.test import Client
        c = Client()
        r = c.post("/api/accounts/login/", data=json.dumps({"email": email, "password": password}),
                   content_type="application/json", HTTP_X_DSP_CLIENT="t")
        return c, r
