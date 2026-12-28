from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import User
from .helpers import OWNER_PW, AccountsCase

DEV_PW = "Developer pass 1"


class DoorCase(AccountsCase):
    def enter(self, email, password, door=None):
        body = {"email": email, "password": password}
        if door:
            body["as"] = door
        return self.post("/api/accounts/login/", body)


@override_settings(ACCOUNTS_DEVELOPER_MODE=True)
class DeveloperDoorTests(DoorCase):
    def setUp(self):
        self.owner = self.make_owner()
        self.dev = service.create_developer("dev@dev.test", "Dev", DEV_PW)

    def test_developer_signs_in_by_the_developer_door_and_can_do_everything(self):
        r = self.enter("dev@dev.test", DEV_PW, "developer")
        self.assertEqual((r.status_code, r.json()["user"]["role"], r.json()["user"]["permissions"]), (200, "developer", ["*"]))

    def test_the_doors_do_not_cross(self):
        self.assertEqual(self.enter("dev@dev.test", DEV_PW).status_code, 401)  # developer by the user door
        self.assertEqual(self.enter("dev@dev.test", DEV_PW, "user").status_code, 401)
        self.assertEqual(self.enter("owner@shop.test", OWNER_PW, "developer").status_code, 401)  # a shop owner by the developer door
        self.assertEqual(self.enter("owner@shop.test", OWNER_PW).status_code, 200)

    def test_wrong_developer_password_counts_towards_the_lock(self):
        for _ in range(5):
            self.assertEqual(self.enter("dev@dev.test", "nope nope nope", "developer").status_code, 401)
        self.assertEqual(self.enter("dev@dev.test", DEV_PW, "developer").status_code, 423)

    def test_the_shop_never_sees_or_touches_the_developer(self):
        c = self.as_user(self.owner)
        rows = c.get("/api/accounts/users/").json()["users"]
        self.assertNotIn("developer", [u["role"] for u in rows])
        r = c.patch(f"/api/accounts/users/{self.dev.id}/", data='{"is_active": false}', content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 404)
        self.assertTrue(User.objects.get(pk=self.dev.pk).is_active)
        made = c.post("/api/accounts/users/", data='{"email":"x@shop.test","display_name":"X","role":"developer","password":"Long enough pass 1"}',
                      content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(made.status_code, 400)

    def test_the_developer_sees_everyone_and_is_not_counted_as_an_admin(self):
        c = self.as_user(self.dev)
        self.assertIn("developer", [u["role"] for u in c.get("/api/accounts/users/").json()["users"]])
        self.assertEqual(User.objects.filter(role="admin", is_active=True).count(), 1)

    def test_the_session_tells_the_page_the_door_exists(self):
        self.assertTrue(self.get("/api/accounts/session/").json()["developer_mode"])

    def test_the_developer_alone_does_not_end_first_set_up(self):
        User.objects.filter(is_owner=True).delete()
        self.assertTrue(service.needs_setup())
        r = self.post("/api/accounts/setup/", {"email": "o2@shop.test", "display_name": "O", "password": OWNER_PW})
        self.assertEqual(r.status_code, 201)                      # the owner can still be made
        self.assertFalse(service.needs_setup())
        again = self.post("/api/accounts/setup/", {"email": "o3@shop.test", "display_name": "O", "password": OWNER_PW})
        self.assertEqual(again.status_code, 409)                  # and only once

    def test_the_developer_sign_in_is_audited_as_such(self):
        from dsp_audit.django_app.models import AuditEntry
        self.enter("dev@dev.test", DEV_PW, "developer")
        self.assertEqual(AuditEntry.objects.filter(action="auth.login").latest("seq").detail["as"], "developer")


class DeveloperModeOffTests(DoorCase):
    def test_off_by_default_so_a_shop_has_no_such_door(self):
        self.make_owner()
        with override_settings(ACCOUNTS_DEVELOPER_MODE=True):
            service.create_developer("dev@dev.test", "Dev", DEV_PW)
        self.assertEqual(self.enter("dev@dev.test", DEV_PW, "developer").status_code, 401)
        self.assertFalse(self.get("/api/accounts/session/").json()["developer_mode"])

    def test_the_account_cannot_even_be_made_when_off(self):
        with self.assertRaises(service.AccountsError) as ctx:
            service.create_developer("dev@dev.test", "Dev", DEV_PW)
        self.assertEqual(ctx.exception.code, "DEVELOPER_OFF")
        with self.assertRaises(CommandError):
            call_command("create_developer")

    @override_settings(ACCOUNTS_DEVELOPER_MODE=True)
    def test_the_command_is_safe_to_run_twice(self):
        call_command("create_developer")
        call_command("create_developer")
        self.assertEqual(User.objects.filter(role="developer").count(), 1)


class QuickSignInTests(AccountsCase):
    def quick(self, **body):
        return self.post("/api/accounts/dev-login/", body)

    @override_settings(ACCOUNTS_DEVELOPER_MODE=True)
    def test_one_click_is_for_the_developer_only(self):
        r = self.quick(**{"as": "developer"})
        self.assertEqual((r.status_code, r.json()["user"]["role"], r.json()["user"]["permissions"]), (200, "developer", ["*"]))
        for body in ({"as": "user", "role": "admin"}, {"as": "user", "role": "cashier"}, {"as": "user"}, {}):
            r = self.quick(**body)
            self.assertEqual((r.status_code, r.json()["code"]), (403, "NOT_ALLOWED"), body)       # no demo admin, manager or cashier
        self.assertFalse(User.objects.exclude(role="developer").exists())
        self.assertEqual(User.objects.filter(role="developer").count(), 1)

    @override_settings(ACCOUNTS_DEVELOPER_MODE=True)
    def test_the_session_it_gives_works(self):
        self.quick(**{"as": "developer"})
        self.assertEqual(self.get("/api/accounts/session/").json()["user"]["role"], "developer")

    @override_settings(ACCOUNTS_DEVELOPER_MODE=False)
    def test_a_shop_has_no_such_door(self):
        r = self.quick(**{"as": "developer"})
        self.assertEqual((r.status_code, r.json()["code"]), (403, "DEVELOPER_OFF"))
        self.assertEqual(self.quick(**{"as": "user"}).status_code, 403)
        self.assertFalse(User.objects.exists())
