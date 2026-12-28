import json

from django.test import TestCase, override_settings

from dsp_accounts.django_app import service as accounts
from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app import service as catalog
from dsp_customers.django_app import service as customers
from dsp_masters.django_app.models import Tax
from dsp_shifts.django_app.models import Shift

MIDDLEWARE = ["dsp_shifts.tests.mw.TestUser"]


@override_settings(ROOT_URLCONF="dsp_shifts.tests.urls", MIDDLEWARE=MIDDLEWARE, SHIFTS_AUDIT_SINK="dsp_audit.django_app.sink.record", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record",
                   CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record", RETURNS_AUDIT_SINK="dsp_audit.django_app.sink.record")
class ShiftCase(TestCase):
    def setUp(self):
        self.owner = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        self.sam = accounts.create_user(self.owner, email="sam@shop.test", display_name="Sam", role="cashier", password="sam-password-1")
        self.ann = accounts.create_user(self.owner, email="ann@shop.test", display_name="Ann", role="cashier", password="ann-password-1")
        tax = Tax.objects.get(rate_bp=500)
        self.p = catalog.create_product(None, {"name": "Sesame 500 ml", "price": "100", "tax_id": str(tax.id), "unit": "pcs", "stock": "100"})

    def call(self, method, path, body=None, user=None):
        extra = {"HTTP_X_TEST_USER": str(user.id)} if user else {}
        if method == "get":
            return self.client.get(path, **extra)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json", **extra)

    def open(self, user, float_=500_00):
        r = self.call("post", "/api/shifts/open/", {"opening_paise": float_}, user)
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["shift"]

    def sell(self, user, qty="1", pay="cash", **extra):
        r = self.call("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": qty}], "pay": pay, **extra}, user)
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["invoice"]


class FlowTests(ShiftCase):
    def test_expected_cash_follows_every_cash_movement(self):
        self.open(self.sam)                                      # float 500
        self.sell(self.sam, "3")                                 # +300 cash
        self.sell(self.sam, "2", pay="upi")                      # upi: not in the drawer
        self.sell(self.ann, "5")                                 # another person's bill: not mine
        bad = self.sell(self.sam, "1")                           # +100 then cancelled: -100
        self.call("post", f"/api/sales/cancel/{bad['id']}/", {"reason": "mistake"}, self.owner)
        first = self.sell(self.sam, "4")                         # +400 cash, of which 1 piece comes back below
        from dsp_sales.django_app.models import InvoiceLine
        lid = InvoiceLine.objects.get(invoice__number=first["number"]).id
        r = self.call("post", "/api/returns/returns/", {"invoice_id": first["id"], "reason": "unopened", "refund_method": "cash", "items": [{"line_id": lid, "qty": "1"}]}, self.sam)
        self.assertEqual(r.status_code, 201, r.content)         # -100 cash back
        self.call("post", "/api/shifts/move/", {"kind": "in", "amount_paise": 50_00, "reason": "change from bank"}, self.sam)
        self.call("post", "/api/shifts/move/", {"kind": "out", "amount_paise": 20_00, "reason": "tea for staff"}, self.sam)
        cur = self.call("get", "/api/shifts/current/", user=self.sam).json()["shift"]
        f = cur["figures"]
        self.assertEqual((f["sales"]["cash"], f["sales"]["upi"], f["cancelled"]["cash"], f["refunds"]["cash"], f["returns"]), (300_00 + 100_00 + 400_00, 200_00, 100_00, 100_00, 1))
        # 500 float + 800 cash bills - 100 cancelled - 100 refund + 50 in - 20 out
        self.assertEqual(cur["expected_paise"], 500_00 + 800_00 - 100_00 - 100_00 + 50_00 - 20_00)

    def test_customer_payment_in_cash_counts(self):
        c = customers.create_customer(None, {"name": "Ravi", "phone": "9876543210"})
        self.open(self.sam, 0)
        self.sell(self.sam, "2", pay="credit", customer_id=str(c.id), paid_now="50")         # 50 now, 150 udhaar
        customers.receive_payment(self.sam, customers.Customer.objects.get(pk=c.pk), {"amount_paise": 100_00, "method": "cash"})
        customers.receive_payment(self.sam, customers.Customer.objects.get(pk=c.pk), {"amount_paise": 30_00, "method": "upi"})
        f = self.call("get", "/api/shifts/current/", user=self.sam).json()["shift"]["figures"]
        self.assertEqual((f["sales"]["cash"], f["udhaar_paise"], f["payments"]["cash"], f["payments"]["upi"]), (50_00, 150_00, 100_00, 30_00))
        self.assertEqual(self.call("get", "/api/shifts/current/", user=self.sam).json()["shift"]["expected_paise"], 150_00)

    def test_close_exact_short_and_note_rule(self):
        self.open(self.sam, 100_00)
        self.sell(self.sam, "1")
        # expected 100 + 100 = 200
        r = self.call("post", "/api/shifts/close/", {"counted_paise": 190_00}, self.sam)
        self.assertEqual((r.status_code, r.json()["code"]), (400, "BAD_VALUE"))          # a short drawer needs a written reason
        r = self.call("post", "/api/shifts/close/", {"counted_paise": 190_00, "note": "gave wrong change"}, self.sam)
        s = r.json()["shift"]
        self.assertEqual((s["status"], s["expected_paise"], s["counted_paise"], s["difference_paise"], s["verdict"]), ("closed", 200_00, 190_00, -10_00, "short"))
        self.assertTrue(AuditEntry.objects.filter(action="shift.closed").exists())
        # closed: figures are frozen even if more bills come later
        self.sell(self.sam, "5")
        again = self.call("get", f"/api/shifts/shifts/{s['id']}/", user=self.sam).json()["shift"]
        self.assertEqual(again["figures"]["sales"]["cash"], 100_00)
        self.assertEqual(self.call("get", "/api/shifts/current/", user=self.sam).json()["shift"], None)

    def test_exact_needs_no_note_and_tolerance(self):
        self.open(self.sam, 0)
        self.sell(self.sam, "1")
        self.assertEqual(self.call("post", "/api/shifts/close/", {"counted_paise": 100_00}, self.sam).status_code, 200)
        self.call("patch", "/api/shifts/settings/", {"note_over_paise": 500}, self.owner)
        self.open(self.sam, 0)
        r = self.call("post", "/api/shifts/close/", {"counted_paise": 3_00}, self.sam)       # 3 rupees extra, under the 5 rupee allowance
        self.assertEqual((r.status_code, r.json()["shift"]["difference_paise"]), (200, 300))


class RuleTests(ShiftCase):
    def test_one_open_shift_and_moves_need_a_shift(self):
        r = self.call("post", "/api/shifts/move/", {"kind": "in", "amount_paise": 100, "reason": "change"}, self.sam)
        self.assertEqual((r.status_code, r.json()["code"]), (409, "NO_SHIFT"))
        self.open(self.sam)
        r = self.call("post", "/api/shifts/open/", {"opening_paise": 100}, self.sam)
        self.assertEqual((r.status_code, r.json()["code"]), (409, "ALREADY_OPEN"))
        self.assertEqual(Shift.objects.filter(status="open").count(), 1)
        self.open(self.ann)                                                                  # another person can have theirs
        for body in ({"kind": "x", "amount_paise": 100, "reason": "change"}, {"kind": "in", "amount_paise": 0, "reason": "change"}, {"kind": "in", "amount_paise": 100, "reason": "x"}):
            self.assertEqual(self.call("post", "/api/shifts/move/", body, self.sam).status_code, 400, body)
        self.assertEqual(self.call("post", "/api/shifts/open/", {"opening_paise": -5}, self.owner).status_code, 400)

    def test_people_see_their_own_shifts_managers_see_all(self):
        self.open(self.sam)
        self.open(self.ann)
        mine = self.call("get", "/api/shifts/shifts/", user=self.sam).json()
        self.assertEqual(mine["total"], 1)
        sid = Shift.objects.get(user_id=str(self.ann.id)).id
        self.assertEqual(self.call("get", f"/api/shifts/shifts/{sid}/", user=self.sam).status_code, 404)
        self.assertEqual(self.call("get", "/api/shifts/shifts/", user=self.owner).json()["total"], 2)
        self.assertEqual(self.call("get", f"/api/shifts/shifts/{sid}/", user=self.owner).status_code, 200)

    def test_no_user_is_refused(self):
        self.assertEqual(self.call("get", "/api/shifts/current/").status_code, 401)


@override_settings(SALES_BILLING_GATE="config.gates.billing_gate")
class RequireShiftTests(ShiftCase):
    def bill(self, user):
        return self.call("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": "1"}], "pay": "cash"}, user=user)

    def test_billing_needs_an_open_shift_only_when_the_shop_asks(self):
        self.assertEqual(self.bill(self.sam).status_code, 201)                                   # off by default
        self.assertEqual(self.call("patch", "/api/shifts/settings/", {"require_shift": "yes"}, user=self.owner).status_code, 400)
        self.assertTrue(self.call("patch", "/api/shifts/settings/", {"require_shift": True}, user=self.owner).json()["require_shift"])
        r = self.bill(self.sam)
        self.assertEqual((r.status_code, r.json()["code"]), (409, "BILLING_BLOCKED"))
        self.call("post", "/api/shifts/open/", {"opening_paise": 0}, user=self.sam)
        self.assertEqual(self.bill(self.sam).status_code, 201)
        self.assertEqual(self.bill(self.ann).status_code, 409)                                   # each person needs their own shift
        self.call("patch", "/api/shifts/settings/", {"require_shift": False}, user=self.owner)
        self.assertEqual(self.bill(self.ann).status_code, 201)
