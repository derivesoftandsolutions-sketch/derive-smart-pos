import unittest

from dsp_accounts.core import (allows, build_role_permissions, check_password, check_pin, check_email, decide,
                               normalize_email, permissions_for)

RULES = [
    ("/api/health", "GET", "@public"),
    ("/api/users", "*", "users.manage"),
    ("/api/licence/status", "GET", "licence.view"),
    ("/api/licence/activate", ["POST"], "licence.manage"),
    ("/api/me", "*", "@authenticated"),
]


class PermissionTests(unittest.TestCase):
    def setUp(self):
        self.table = build_role_permissions()

    def test_admin_can_do_everything(self):
        self.assertTrue(allows(permissions_for("admin", table=self.table), "anything.at.all"))

    def test_cashier_bills_and_nothing_more(self):
        p = permissions_for("cashier", table=self.table)
        for ok in ("pos.use", "printing.print", "catalog.view", "licence.view"):
            self.assertTrue(allows(p, ok), ok)
        for no in ("catalog.edit", "discounts.apply", "users.manage", "licence.manage", "bills.cancel",
                   "reports.view", "backup.manage", "settings.manage", "audit.view", "printing.manage"):
            self.assertFalse(allows(p, no), no)

    def test_cancel_bill_switch_grants_only_that(self):
        p = permissions_for("cashier", {"can_cancel_bill": True}, self.table)
        self.assertTrue(allows(p, "bills.cancel"))
        self.assertFalse(allows(p, "discounts.apply"))
        self.assertFalse(allows(permissions_for("cashier", {"can_cancel_bill": False}, self.table), "bills.cancel"))

    def test_manager_runs_the_shop_but_not_users_licence_or_backup(self):
        p = permissions_for("manager", table=self.table)
        for ok in ("catalog.edit", "discounts.apply", "bills.cancel", "reports.view", "printing.manage"):
            self.assertTrue(allows(p, ok), ok)
        for no in ("users.manage", "licence.manage", "backup.manage", "settings.manage", "audit.view"):
            self.assertFalse(allows(p, no), no)

    def test_host_can_add_but_not_remove(self):
        t = build_role_permissions({"cashier": ["oil.sell"], "robot": ["x"]})
        self.assertTrue(allows(permissions_for("cashier", table=t), "oil.sell"))
        self.assertTrue(allows(permissions_for("cashier", table=t), "pos.use"))
        self.assertNotIn("robot", t)

    def test_unknown_role_has_nothing(self):
        self.assertFalse(allows(permissions_for("ghost", table=self.table), "pos.use"))


class GuardTests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(decide("/api/health/", "GET", RULES).kind, "public")
        self.assertEqual(decide("/api/me", "POST", RULES).kind, "login")
        d = decide("/api/users/abc/reset/", "POST", RULES)
        self.assertEqual((d.kind, d.permission), ("permission", "users.manage"))

    def test_unknown_path_and_wrong_method_are_refused(self):
        self.assertEqual(decide("/api/secret", "GET", RULES).kind, "no_rule")
        self.assertEqual(decide("/api/health", "POST", RULES).kind, "no_rule")
        self.assertEqual(decide("/api/licence/activate", "GET", RULES).kind, "no_rule")

    def test_prefix_needs_a_whole_segment(self):
        self.assertEqual(decide("/api/usersx", "GET", RULES).kind, "no_rule")
        self.assertEqual(decide("/api/licence/statusx", "GET", RULES).kind, "no_rule")
        self.assertEqual(decide("/api/healthcheck", "GET", RULES).kind, "no_rule")

    def test_first_match_wins(self):
        rules = [("/api/x/secret", "*", "admin.only"), ("/api/x", "*", "@authenticated")]
        self.assertEqual(decide("/api/x/secret", "GET", rules).permission, "admin.only")
        self.assertEqual(decide("/api/x/other", "GET", rules).kind, "login")

    def test_trailing_slash_and_traversal_text_do_not_help(self):
        self.assertEqual(decide("/api/users/", "GET", RULES).kind, "permission")
        for odd in ("/api/health/../users", "/api/health/./x", "/api//users", "/api/users//", "/api\\users",
                    "/api/health/\x00", "api/health"):
            self.assertEqual(decide(odd, "GET", RULES).kind, "bad_path", repr(odd))
        self.assertEqual(decide("", "GET", []).kind, "bad_path")


class PolicyTests(unittest.TestCase):
    def test_email(self):
        self.assertEqual(normalize_email("  Ravi.K@Shop.test "), "ravi.k@shop.test")
        self.assertIsNone(check_email("ravi.k@shop.test"))
        for bad in ("ab", "a b@x.com", "ravi", "ravi@", "@shop.test", "ravi@shop", "-ravi@x.com", "x" * 250 + "@a.com", "", "रवि@x.com"):
            self.assertIsNotNone(check_email(bad), bad)

    def test_password(self):
        self.assertIsNone(check_password("correct horse battery"))
        for bad in ("short", "password123", "aaaaaaaa", "Owner1234", "x" * 129):
            if bad == "Owner1234":
                self.assertIsNotNone(check_password("owner1234", email="owner1234"))
            else:
                self.assertIsNotNone(check_password(bad), bad)
        self.assertIsNotNone(check_password(None))

    def test_pin(self):
        self.assertIsNone(check_pin("4826"))
        for bad in ("123", "123456789", "12a4", "1234", "0000", "7777", "", None):
            self.assertIsNotNone(check_pin(bad), bad)


if __name__ == "__main__":
    unittest.main()
