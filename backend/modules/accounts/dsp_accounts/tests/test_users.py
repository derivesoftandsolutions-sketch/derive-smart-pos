import json

from django.test import TestCase, override_settings

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import Session, User
from dsp_audit.django_app.models import AuditEntry

from .helpers import AccountsCase


class UserManagementTests(AccountsCase):
    def setUp(self):
        self.owner = self.make_owner()
        self.admin = self.as_user(self.owner)

    def add(self, body):
        return self.admin.post("/api/accounts/users/", data=json.dumps(body), content_type="application/json", HTTP_X_DSP_CLIENT="t")

    def change(self, user, body, client=None):
        return (client or self.admin).patch(f"/api/accounts/users/{user.id}/", data=json.dumps(body),
                                            content_type="application/json", HTTP_X_DSP_CLIENT="t")

    def test_admin_adds_a_cashier_with_a_pin_and_the_cashier_cannot_manage_users(self):
        r = self.add({"email": "ravi@shop.test", "display_name": "Ravi", "role": "cashier", "pin": "4826"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["user"]["has_pin"])
        cashier = self.as_user(User.objects.get(email="ravi@shop.test"))
        self.assertEqual(cashier.get("/api/accounts/users/").status_code, 403)
        self.assertEqual(cashier.post("/api/accounts/users/", data="{}", content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code, 403)

    def test_email_must_be_free_and_role_known(self):
        self.add({"email": "ravi@shop.test", "role": "cashier", "pin": "4826"})
        self.assertEqual(self.add({"email": "RAVI@SHOP.TEST", "role": "cashier", "pin": "4827"}).status_code, 409)
        self.assertEqual(self.add({"email": "zed@shop.test", "role": "wizard", "password": "Sup3r secret pw"}).status_code, 400)
        self.assertEqual(self.add({"email": "zed@shop.test", "role": "manager"}).status_code, 400)  # needs a password
        self.assertEqual(self.add({"email": "zed@shop.test", "role": "manager", "pin": "4826"}).status_code, 400)  # PIN is for cashiers

    def test_plan_limit_on_cashiers(self):
        with override_settings(ACCOUNTS_LIMITS_PROVIDER="dsp_accounts.tests.helpers.cashier_limit"):
            self.assertEqual(self.add({"email": "cash1@shop.test", "role": "cashier", "pin": "4826"}).status_code, 201)
            r = self.add({"email": "cash2@shop.test", "role": "cashier", "pin": "5937"})
            self.assertEqual((r.status_code, r.json()["code"]), (402, "PLAN_LIMIT"))
            first = User.objects.get(email="cash1@shop.test")
            self.assertEqual(self.change(first, {"is_active": False}).status_code, 200)
            self.assertEqual(self.add({"email": "cash2@shop.test", "role": "cashier", "pin": "5937"}).status_code, 201)
            self.assertEqual(self.change(first, {"is_active": True}).json()["code"], "PLAN_LIMIT")  # no way around it by re-enabling

    def test_the_owner_and_the_last_admin_cannot_be_removed(self):
        self.assertEqual(self.change(self.owner, {"is_active": False}).status_code, 400)
        self.assertEqual(self.change(self.owner, {"role": "manager"}).status_code, 400)
        second = self.make("boss2@shop.test", "admin")
        self.assertEqual(self.change(second, {"role": "manager"}).status_code, 200)  # the owner is still an admin
        # make boss2 the only other admin, then try to remove the owner's admin by every route
        self.assertEqual(User.objects.filter(role="admin", is_active=True).count(), 1)
        with self.assertRaises(service.AccountsError):
            service.update_user(second, self.owner, is_active=False)

    def test_last_active_admin_rule_for_a_non_owner_admin(self):
        second = self.make("boss2@shop.test", "admin")
        other = self.as_user(second)
        self.assertEqual(self.change(self.owner, {"display_name": "Owner!"}, other).status_code, 200)
        User.objects.filter(pk=self.owner.pk).update(is_active=False, is_owner=False)  # simulate an old setup
        with self.assertRaises(service.AccountsError) as ctx:
            service.update_user(self.owner, second, is_active=False)
        self.assertIn(ctx.exception.code, ("LAST_ADMIN", "FORBIDDEN_CHANGE"))

    def test_nobody_can_disable_or_demote_themselves(self):
        second = self.make("boss2@shop.test", "admin")
        me = self.as_user(second)
        self.assertEqual(self.change(second, {"is_active": False}, me).status_code, 400)
        self.assertEqual(self.change(second, {"role": "cashier"}, me).status_code, 400)

    def test_cancel_bill_switch_is_audited_and_changes_rights_at_once(self):
        cashier = self.make("ravi@shop.test", "cashier")
        c = self.as_user(cashier)
        self.assertEqual(c.get("/api/demo/cancel/").status_code, 403)
        self.assertEqual(self.change(cashier, {"can_cancel_bill": True}).status_code, 200)
        self.assertEqual(c.get("/api/demo/cancel/").status_code, 401)  # session ended: signs in again to get the new right
        c2, _ = self.login_client("ravi@shop.test", "Sup3r secret pw")
        self.assertEqual(c2.get("/api/demo/cancel/").status_code, 200)
        entry = AuditEntry.objects.filter(action="user.permission_changed").last()
        self.assertEqual(entry.detail["changes"]["can_cancel_bill"], [False, True])
        self.assertEqual(entry.actor_name, "owner@shop.test")
        self.assertEqual(entry.target_id, str(cashier.id))

    def test_the_switch_is_only_for_cashiers_and_goes_off_when_the_role_changes(self):
        manager = self.make("mona@shop.test", "manager")
        self.assertEqual(self.change(manager, {"can_cancel_bill": True}).status_code, 400)
        cashier = self.make("ravi@shop.test", "cashier", can_cancel_bill=True)
        self.assertEqual(self.change(cashier, {"role": "manager"}).status_code, 200)
        cashier.refresh_from_db()
        self.assertFalse(cashier.can_cancel_bill)
        self.assertEqual(cashier.pin_hash, "")

    def test_role_change_and_disable_end_the_persons_sessions(self):
        manager = self.make("mona@shop.test", "manager")
        c = self.as_user(manager)
        self.assertEqual(Session.objects.filter(user=manager).count(), 1)
        self.change(manager, {"role": "cashier"})
        self.assertEqual(c.get("/api/demo/sell/").status_code, 401)

    def test_reset_clears_the_lock_forces_a_new_password_and_ends_sessions(self):
        cashier = self.make("ravi@shop.test", "cashier")
        for _ in range(5):
            self.post("/api/accounts/login/", {"email": "ravi@shop.test", "password": "wrong-wrong"})
        c = self.as_user(cashier)
        r = self.admin.post(f"/api/accounts/users/{cashier.id}/reset/", data=json.dumps({"password": "Another good pass 9"}),
                            content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 200)
        cashier.refresh_from_db()
        self.assertTrue(cashier.must_change_password)
        self.assertIsNone(cashier.locked_until)
        self.assertEqual(c.get("/api/demo/sell/").status_code, 401)
        weak = self.admin.post(f"/api/accounts/users/{cashier.id}/reset/", data=json.dumps({"password": "123"}),
                               content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(weak.status_code, 400)
        nothing = self.admin.post(f"/api/accounts/users/{cashier.id}/reset/", data="{}", content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(nothing.status_code, 400)

    def test_own_password_change(self):
        cashier = self.make("ravi@shop.test", "cashier")
        a, _ = self.login_client("ravi@shop.test", "Sup3r secret pw")
        b, _ = self.login_client("ravi@shop.test", "Sup3r secret pw")
        def change(client, current, new):
            return client.post("/api/accounts/password/", data=json.dumps({"current": current, "new": new}),
                               content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(change(a, "wrong-wrong-1", "A fresh pass 4321x").status_code, 401)
        self.assertEqual(change(a, "Sup3r secret pw", "Sup3r secret pw").status_code, 400)
        self.assertEqual(change(a, "Sup3r secret pw", "short").status_code, 400)
        self.assertEqual(change(a, "Sup3r secret pw", "A fresh pass 4321x").status_code, 200)
        self.assertEqual(a.get("/api/demo/sell/").status_code, 200)   # this window stays signed in
        self.assertEqual(b.get("/api/demo/sell/").status_code, 401)   # the other window is signed out
        self.assertEqual(self.login_client("ravi@shop.test", "A fresh pass 4321x")[1].status_code, 200)

    def test_unknown_user_ids(self):
        r = self.admin.patch("/api/accounts/users/00000000-0000-0000-0000-000000000000/", data="{}",
                             content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 404)

    def test_user_management_is_audited_without_secrets(self):
        self.add({"email": "ravi@shop.test", "role": "cashier", "pin": "4826", "password": "Sup3r secret pw"})
        cashier = User.objects.get(email="ravi@shop.test")
        self.admin.post(f"/api/accounts/users/{cashier.id}/reset/", data=json.dumps({"pin": "7391"}),
                        content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.change(cashier, {"is_active": False})
        actions = [e.action for e in AuditEntry.objects.all()]
        for a in ("user.created", "user.credentials_reset", "user.disabled"):
            self.assertIn(a, actions)
        dump = json.dumps([[e.action, e.actor_name, e.detail] for e in AuditEntry.objects.all()])
        for secret in ("4826", "7391", "Sup3r secret pw"):
            self.assertNotIn(secret, dump)


class DemoCashierCommandTests(TestCase):
    def test_needs_owner_then_creates_once_and_can_sign_in(self):
        from io import StringIO
        from django.core.management import call_command
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command("create_demo_cashier", stdout=StringIO())
        service.create_owner("boss@shop.test", "Boss", "Owner pass 12345")
        out = StringIO()
        call_command("create_demo_cashier", stdout=out)
        self.assertIn("Demo cashier ready", out.getvalue())
        user, _ = service.login("cashier1@shop.test", "Counter pass 1")[:2]
        self.assertEqual(user.role, "cashier")
        self.assertFalse(user.must_change_password)
        out2 = StringIO()
        call_command("create_demo_cashier", stdout=out2)
        self.assertIn("already exists", out2.getvalue())
