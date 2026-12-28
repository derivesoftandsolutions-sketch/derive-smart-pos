"""Host-level checks: the real route table in config/auth_rules.py, with the sign-in guard switched on."""
import json

from django.test import Client, TestCase, override_settings


@override_settings(ACCOUNTS_ENFORCE=True, ACCOUNTS_DEVELOPER_MODE=True)
class RouteTableTests(TestCase):
    def client_as(self, door, role="admin"):
        """A client signed in as a person of that role (made here, with a real session): there is no one-click door for anyone but the developer."""
        from dsp_accounts.django_app import conf
        from dsp_accounts.django_app.models import User
        from dsp_accounts.django_app.service import start_session
        if door == "developer":
            c = Client()
            self.assertEqual(c.post("/api/accounts/dev-login/", json.dumps({"as": "developer"}), content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code, 200)
            return c
        user, _ = User.objects.get_or_create(email=f"{role}@route.test", defaults={"display_name": role.title(), "role": role, "password_hash": "x"})
        raw, _ = start_session(user, "127.0.0.1", "test")
        c = Client()
        c.cookies[conf.cookie_name()] = raw
        return c

    def send(self, c, method, path, body=None):
        return getattr(c, method)(path, json.dumps(body or {}), content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code

    def test_health_is_open_and_everything_else_needs_a_sign_in(self):
        c = Client()
        self.assertEqual(c.get("/api/health/").status_code, 200)
        for path in ("/api/masters/brands/", "/api/catalog/products/", "/api/audit/entries/", "/api/accounts/users/"):
            self.assertEqual(c.get(path).status_code, 401, path)

    def test_masters_permissions_by_role(self):
        brand, unit = {"name": "Fortune"}, {"code": "qtl", "name": "Quintal"}
        tax, cur = {"name": "Cess", "rate": "1"}, {"code": "USD", "symbol": "$", "name": "US Dollar"}
        cashier, manager, admin = self.client_as("user", "cashier"), self.client_as("user", "manager"), self.client_as("user", "admin")
        for c in (cashier, manager, admin):
            for kind in ("brands", "units", "taxes", "currencies"):
                self.assertEqual(c.get(f"/api/masters/{kind}/").status_code, 200, kind)  # everybody reads
        self.assertEqual(self.send(cashier, "post", "/api/masters/brands/", brand), 403)
        self.assertEqual(self.send(manager, "post", "/api/masters/brands/", brand), 201)
        self.assertEqual(self.send(manager, "post", "/api/masters/units/", unit), 201)
        self.assertEqual(self.send(manager, "post", "/api/masters/taxes/", tax), 403)
        self.assertEqual(self.send(manager, "post", "/api/masters/currencies/", cur), 403)
        self.assertEqual(self.send(admin, "post", "/api/masters/taxes/", tax), 201)
        self.assertEqual(self.send(admin, "post", "/api/masters/currencies/", cur), 201)

    def test_the_audit_log_is_for_the_admin_only(self):
        self.assertEqual(self.client_as("user", "manager").get("/api/audit/entries/").status_code, 403)
        self.assertEqual(self.client_as("user", "admin").get("/api/audit/entries/").status_code, 200)

    def test_shop_details_read_by_all_changed_by_admin_only(self):
        cashier, manager, admin = self.client_as("user", "cashier"), self.client_as("user", "manager"), self.client_as("user", "admin")
        for c in (cashier, manager, admin):
            self.assertEqual(c.get("/api/store/").status_code, 200)
        self.assertEqual(self.send(cashier, "patch", "/api/store/", {"name": "X"}), 403)
        self.assertEqual(self.send(manager, "patch", "/api/store/", {"name": "X"}), 403)
        self.assertEqual(self.send(admin, "patch", "/api/store/", {"name": "Root and Seed"}), 200)
        self.assertEqual(cashier.get("/api/store/").json()["store"]["name"], "Root and Seed")

    def test_pos_options_read_by_cashier_changed_by_admin_only(self):
        cashier, admin = self.client_as("user", "cashier"), self.client_as("user", "admin")
        self.assertEqual(cashier.get("/api/store/pos-options/").status_code, 200)
        self.assertEqual(self.send(cashier, "patch", "/api/store/pos-options/", {"pos_scan": False}), 403)
        self.assertEqual(self.send(admin, "patch", "/api/store/pos-options/", {"pos_scan": False}), 200)

    def test_sales_permissions_own_bills_and_hidden_cost(self):
        admin, manager, cashier = self.client_as("user", "admin"), self.client_as("user", "manager"), self.client_as("user", "cashier")
        tax = next(t for t in admin.get("/api/masters/taxes/").json()["taxes"] if t["rate_bp"] == 500)["id"]
        pid = admin.post("/api/catalog/products/", json.dumps({"name": "Oil", "price": "100", "cost": "60", "tax_id": tax, "stock": "20", "unit": "pcs"}),
                         content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["product"]["id"]
        bill = {"lines": [{"product_id": pid, "qty": "1"}], "pay": "cash"}
        mine = cashier.post("/api/sales/invoices/", json.dumps(bill), content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(mine.status_code, 201)
        inv = mine.json()["invoice"]
        self.assertNotIn("cost_paise", inv["lines"][0])   # a cashier never gets the purchase price
        self.assertNotIn("profit_paise", inv)
        self.assertEqual(self.send(cashier, "post", "/api/sales/invoices/", {**bill, "discount": {"mode": "percent", "value": "5"}}), 403)
        self.assertEqual(self.send(cashier, "post", f"/api/sales/cancel/{inv['id']}/", {"reason": "mistake"}), 403)
        theirs = admin.post("/api/sales/invoices/", json.dumps(bill), content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["invoice"]
        self.assertEqual(cashier.get("/api/sales/invoices/").json()["total"], 1)              # only their own
        self.assertEqual(cashier.get(f"/api/sales/invoices/{theirs['id']}/").status_code, 404)
        self.assertEqual(manager.get("/api/sales/invoices/").json()["total"], 2)              # the manager sees all
        detail = manager.get(f"/api/sales/invoices/{inv['id']}/").json()["invoice"]
        self.assertEqual((detail["lines"][0]["cost_paise"], detail["profit_paise"]), (6000, 3524))  # 100.00 includes 5% GST: 95.24 before GST, minus the 60.00 purchase price
        self.assertEqual(self.send(manager, "post", f"/api/sales/cancel/{inv['id']}/", {"reason": "mistake"}), 200)
        self.assertEqual(self.send(cashier, "patch", "/api/sales/settings/", {"invoice_prefix": "X"}), 403)
        self.assertEqual(self.send(admin, "patch", "/api/sales/settings/", {"invoice_prefix": "RS"}), 200)
        self.assertEqual(cashier.get("/api/sales/settings/").status_code, 200)

    def test_customers_permissions(self):
        admin, manager, cashier = self.client_as("user", "admin"), self.client_as("user", "manager"), self.client_as("user", "cashier")
        made = cashier.post("/api/customers/", json.dumps({"name": "Ravi Kumar", "phone": "9876543210"}), content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(made.status_code, 201)
        cid = made.json()["customer"]["id"]
        self.assertEqual(cashier.get("/api/customers/").status_code, 200)
        self.assertEqual(self.send(cashier, "post", f"/api/customers/payment/{cid}/", {"amount_paise": 100, "method": "cash"}), 200)
        self.assertEqual(self.send(cashier, "patch", f"/api/customers/{cid}/", {"credit_limit_paise": 5}), 403)      # the limit is for the manager
        self.assertEqual(self.send(cashier, "post", f"/api/customers/adjust/{cid}/", {"amount_paise": -100, "note": "write off"}), 403)
        self.assertEqual(self.send(manager, "patch", f"/api/customers/{cid}/", {"credit_limit_paise": 500000}), 200)
        self.assertEqual(self.send(manager, "post", f"/api/customers/adjust/{cid}/", {"amount_paise": 100, "note": "fix mistake"}), 200)
        self.assertEqual(admin.get("/api/customers/").status_code, 200)

    def test_ledger_is_for_manager_and_admin(self):
        admin, manager, cashier = self.client_as("user", "admin"), self.client_as("user", "manager"), self.client_as("user", "cashier")
        self.assertEqual(cashier.get("/api/reports/ledger/").status_code, 403)
        self.assertEqual(cashier.get("/api/reports/ledger.csv").status_code, 403)
        for c in (manager, admin):
            r = c.get("/api/reports/ledger/")
            self.assertEqual(r.status_code, 200)
            self.assertIn("profit_paise", r.json()["totals"])
        self.assertEqual(manager.get("/api/reports/ledger.csv?group=product").status_code, 200)

    def test_printing_permissions(self):
        admin, manager, cashier = self.client_as("user", "admin"), self.client_as("user", "manager"), self.client_as("user", "cashier")
        tax = next(t for t in admin.get("/api/masters/taxes/").json()["taxes"] if t["rate_bp"] == 500)["id"]
        pid = admin.post("/api/catalog/products/", json.dumps({"name": "Oil", "price": "100", "tax_id": tax, "stock": "20", "unit": "pcs"}),
                         content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["product"]["id"]
        bill = {"lines": [{"product_id": pid, "qty": "1"}], "pay": "cash"}
        mine = cashier.post("/api/sales/invoices/", json.dumps(bill), content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["invoice"]
        theirs = admin.post("/api/sales/invoices/", json.dumps(bill), content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["invoice"]
        self.assertEqual(cashier.get("/api/printing/settings/").status_code, 200)
        self.assertEqual(self.send(cashier, "patch", "/api/printing/settings/", {"copies": 2}), 403)
        self.assertEqual(self.send(manager, "patch", "/api/printing/settings/", {"copies": 2}), 200)
        self.assertEqual(cashier.get("/api/printing/devices/").status_code, 403)
        self.assertEqual(self.send(cashier, "post", "/api/printing/test/"), 403)
        self.assertEqual(cashier.get(f"/api/printing/preview/{mine['id']}/").status_code, 200)
        self.assertEqual(cashier.get(f"/api/printing/preview/{theirs['id']}/").status_code, 404)   # only their own bills
        self.assertEqual(self.send(cashier, "post", f"/api/printing/print/{theirs['id']}/"), 404)
        self.assertEqual(manager.get(f"/api/printing/preview/{theirs['id']}/").status_code, 200)

    def test_one_shop_code_starts_product_codes_and_bill_numbers(self):
        admin = self.client_as("user", "admin")
        self.assertEqual(self.send(admin, "patch", "/api/store/", {"code_prefix": "rs"}), 200)
        tax = admin.get("/api/masters/taxes/").json()["taxes"][0]["id"]
        p = admin.post("/api/catalog/products/", json.dumps({"name": "Oil", "price": "100", "tax_id": tax, "stock": "5", "unit": "pcs"}),
                       content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["product"]
        self.assertEqual(p["code"], "RS0001")
        inv = admin.post("/api/sales/invoices/", json.dumps({"lines": [{"product_id": p["id"], "qty": "1"}], "pay": "cash"}),
                         content_type="application/json", HTTP_X_DSP_CLIENT="t").json()["invoice"]
        self.assertEqual(inv["number"], "RS00001")
