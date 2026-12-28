import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app import service as catalog
from dsp_catalog.django_app.models import Product, StockMovement
from dsp_masters.django_app.models import Tax
from dsp_sales.django_app.models import Invoice


@override_settings(ROOT_URLCONF="dsp_sales.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class SalesCase(TestCase):
    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get("/api/sales/" + path)
        return getattr(self.client, method)("/api/sales/" + path, data=json.dumps(body or {}), content_type="application/json")

    def product(self, **kw):
        tax = Tax.objects.get(rate_bp=500)
        body = {"name": "Sesame 500 ml", "price": "105", "tax_id": str(tax.id), "unit": "pcs", "stock": "10", **kw}
        return catalog.create_product(None, body)

    def sell(self, items, **extra):
        body = {"lines": [{"product_id": str(p.id), "qty": q} for p, q in items], "pay": "cash", **extra}
        return self.call("post", "invoices/", body)


class MakeBillTests(SalesCase):
    def test_bill_totals_stock_and_number(self):
        a = self.product()
        b = self.product(name="Sesame 1 ltr", price="200", tax_inclusive=False, stock="3", cost="150")
        r = self.sell([(a, "2"), (b, "1")], discount={"mode": "percent", "value": "10"}, cash_given="500")
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()["invoice"]
        self.assertEqual((inv["number"], inv["subtotal_paise"], inv["discount_paise"], inv["tax_paise"], inv["total_paise"]), ("INV00001", 41000, 4100, 1800, 37800))
        self.assertEqual((inv["cash_given_paise"], inv["change_paise"]), (50000, 12200))
        self.assertEqual([l["qty"] for l in inv["lines"]], ["2", "1"])
        a.refresh_from_db(); b.refresh_from_db()
        self.assertEqual((a.stock_milli, b.stock_milli), (8000, 2000))
        move = StockMovement.objects.filter(product=a).first()
        self.assertEqual((move.reason, move.note, move.delta_milli), ("sale", "INV00001", -2000))
        self.assertEqual(self.sell([(a, "1")]).json()["invoice"]["number"], "INV00002")
        self.assertIn("invoice.created", list(AuditEntry.objects.values_list("action", flat=True)))

    def test_prices_come_from_the_server_and_old_bills_keep_their_snapshot(self):
        a = self.product(cost="70")
        inv = self.sell([(a, "1")]).json()["invoice"]
        catalog.update_product(None, a, {"price": "999", "cost": "500"})
        again = self.call("get", f"invoices/{inv['id']}/").json()["invoice"]
        self.assertEqual((again["lines"][0]["price_paise"], again["lines"][0]["cost_paise"]), (10500, 7000))
        self.assertEqual(self.sell([(a, "1")]).json()["invoice"]["total_paise"], 99900)

    def test_same_product_twice_is_merged(self):
        a = self.product()
        inv = self.sell([(a, "1"), (a, "2")]).json()["invoice"]
        self.assertEqual((len(inv["lines"]), inv["lines"][0]["qty"]), (1, "3"))

    def test_not_enough_stock_saves_nothing_and_keeps_the_number(self):
        a = self.product(stock="2"); b = self.product(name="Soap", price="10", stock="5")
        r = self.sell([(b, "1"), (a, "3")])
        self.assertEqual((r.status_code, r.json()["code"]), (409, "STOCK_SHORT"))
        self.assertEqual(Invoice.objects.count(), 0)
        b.refresh_from_db(); self.assertEqual(b.stock_milli, 5000)  # the first line's stock change was rolled back too
        self.assertEqual(self.sell([(b, "1")]).json()["invoice"]["number"], "INV00001")

    def test_untracked_products_sell_without_stock_changes(self):
        a = self.product(track_stock=False, stock="")
        self.assertEqual(self.sell([(a, "100")]).status_code, 201)

    def test_loose_units_take_decimals_and_pieces_do_not(self):
        rice = self.product(name="Rice", unit="kg", price="50", stock="20")
        self.assertEqual(self.sell([(rice, "2.5")]).json()["invoice"]["total_paise"], 12500)
        pcs = self.product()
        self.assertEqual(self.sell([(pcs, "1.5")]).json()["code"], "BAD_QTY")

    def test_refusals(self):
        a = self.product()
        self.assertEqual(self.call("post", "invoices/", {"lines": [], "pay": "cash"}).json()["code"], "EMPTY_BILL")
        self.assertEqual(self.call("post", "invoices/", {"lines": [{"product_id": str(a.id), "qty": "1"}], "pay": "bitcoin"}).json()["code"], "BAD_PAYMENT")
        self.assertEqual(self.call("post", "invoices/", {"lines": [{"product_id": "nope", "qty": "1"}], "pay": "cash"}).json()["code"], "BAD_PRODUCT")
        self.assertEqual(self.sell([(a, "0")]).json()["code"], "BAD_QTY")
        self.assertEqual(self.sell([(a, "1")], cash_given="50").json()["code"], "CASH_SHORT")
        self.assertEqual(self.sell([(a, "1")], discount={"mode": "amount", "value": "abc"}).json()["code"], "BAD_DISCOUNT")
        catalog.update_product(None, a, {"is_active": False})
        self.assertEqual(self.sell([(a, "1")]).json()["code"], "PRODUCT_HIDDEN")
        self.assertEqual(Invoice.objects.count(), 0)

    def test_profit_counts_known_costs_before_gst(self):
        a = self.product(cost="70")           # 105 incl 5% GST: 100 before GST, cost 70 -> profit 30 per piece
        b = self.product(name="No cost")      # purchase price unknown
        inv = self.sell([(a, "2"), (b, "1")]).json()["invoice"]
        self.assertEqual((inv["profit_paise"], inv["profit_unknown_lines"]), (6000, 1))


    def test_profit_for_a_price_with_gst_on_top_is_not_reduced_by_the_gst(self):
        a = self.product(price="200", tax_inclusive=False, cost="150")   # sells for 200 + 10 GST; the 200 is already before GST
        inv = self.sell([(a, "1")]).json()["invoice"]
        self.assertEqual((inv["total_paise"], inv["profit_paise"]), (21000, 5000))
        b = self.product(name="Mixed", price="200", tax_inclusive=False, cost="150")
        inv = self.sell([(b, "1")], discount={"mode": "amount", "value": "20"}).json()["invoice"]
        self.assertEqual(inv["profit_paise"], 3000)  # 200 - 20 discount - 150 cost


class ScaleAuditTests(SalesCase):
    def test_weights_from_a_scale_are_kept_in_the_audit_entry(self):
        a = self.product(name="Onion", unit="kg", price="40", stock="50")
        r = self.sell([(a, "1.250")], scale=[{"product_id": str(a.id), "grams": 1250}, {"product_id": "x", "grams": -5}, "junk"])
        self.assertEqual(r.status_code, 201, r.content)
        e = AuditEntry.objects.filter(action="invoice.created").first()
        self.assertEqual(e.detail["scale"], [{"product_id": str(a.id), "grams": 1250}])

    def test_a_bill_without_scale_has_no_scale_entry(self):
        a = self.product()
        self.sell([(a, "1")], scale="nonsense")
        self.assertNotIn("scale", AuditEntry.objects.filter(action="invoice.created").first().detail)


class CancelTests(SalesCase):
    def test_cancel_returns_stock_once_and_needs_a_reason(self):
        a = self.product()
        inv = self.sell([(a, "4")]).json()["invoice"]
        self.assertEqual(self.call("post", f"cancel/{inv['id']}/", {"reason": " "}).json()["code"], "BAD_REASON")
        r = self.call("post", f"cancel/{inv['id']}/", {"reason": "Customer changed mind"})
        self.assertEqual((r.status_code, r.json()["invoice"]["status"]), (200, "cancelled"))
        a.refresh_from_db(); self.assertEqual(a.stock_milli, 10000)
        self.assertEqual(StockMovement.objects.filter(product=a).first().reason, "sale_cancel")
        self.assertEqual(self.call("post", f"cancel/{inv['id']}/", {"reason": "again please"}).status_code, 409)
        self.assertEqual(Invoice.objects.get(pk=inv["id"]).cancel_reason, "Customer changed mind")
        self.assertIn("invoice.cancelled", list(AuditEntry.objects.values_list("action", flat=True)))
        self.assertEqual(self.call("post", "cancel/00000000-0000-0000-0000-000000000000/", {"reason": "xxx"}).status_code, 404)


class ListAndSettingsTests(SalesCase):
    def test_list_filters(self):
        a = self.product()
        one = self.sell([(a, "1")], customer_name="Asha").json()["invoice"]
        self.sell([(a, "1")])
        self.call("post", f"cancel/{one['id']}/", {"reason": "wrong item"})
        r = self.call("get", "invoices/").json()
        self.assertEqual((r["total"], [i["number"] for i in r["invoices"]]), (2, ["INV00002", "INV00001"]))
        self.assertNotIn("lines", r["invoices"][0])
        self.assertEqual(self.call("get", "invoices/?status=cancelled").json()["total"], 1)
        self.assertEqual(self.call("get", "invoices/?q=asha").json()["total"], 1)
        self.assertEqual(self.call("get", "invoices/?q=INV00002").json()["total"], 1)
        self.assertEqual(self.call("get", "invoices/?from=2999-01-01").json()["total"], 0)
        self.assertEqual(self.call("get", "invoices/?from=2000-01-01&to=2999-01-01").json()["total"], 2)

    def test_numbering_settings(self):
        a = self.product()
        self.assertEqual(self.call("get", "settings/").json()["settings"]["next_number"], "INV00001")
        r = self.call("patch", "settings/", {"invoice_prefix": "rs", "invoice_digits": 4}).json()["settings"]
        self.assertEqual(r["next_number"], "RS0001")
        self.assertEqual(self.sell([(a, "1")]).json()["invoice"]["number"], "RS0001")
        for bad in ({"invoice_prefix": "toolong1"}, {"invoice_digits": 0}, {"invoice_digits": 11}, {"invoice_prefix": 5}, {"invoice_prefix": "ABCDEF", "invoice_digits": 11}):
            self.assertEqual(self.call("patch", "settings/", bad).status_code, 400, bad)
        self.assertEqual(self.call("patch", "settings/", {"invoice_prefix": "ABCDEF", "invoice_digits": 10}).json()["settings"]["next_number"], "ABCDEF0000000002")
        self.assertEqual(self.call("patch", "settings/", {"invoice_prefix": "ABCDEFG"}).status_code, 400)


def shop_rs():
    return "RS"


class SharedPrefixTests(SalesCase):
    @override_settings(SALES_SHARED_PREFIX="dsp_sales.tests.test_api.shop_rs")
    def test_the_shop_code_starts_every_bill_number(self):
        s = self.call("get", "settings/").json()["settings"]
        self.assertEqual((s["invoice_prefix"], s["invoice_prefix_shared"], s["next_number"]), ("RS", True, "RS00001"))
        a = self.product()
        self.assertEqual(self.sell([(a, "1")]).json()["invoice"]["number"], "RS00001")
        self.assertEqual(self.call("patch", "settings/", {"invoice_prefix": "ZZ"}).json()["code"], "BAD_SETTING")
        self.assertEqual(self.call("patch", "settings/", {"invoice_digits": 4}).json()["settings"]["next_number"], "RS0002")


class SummaryTests(SalesCase):
    def test_today_totals_profit_and_cancel(self):
        a = self.product(cost="70")
        self.sell([(a, "2")])
        r = self.sell([(a, "1")], pay="upi")
        self.call("post", f"cancel/{r.json()['invoice']['id']}/", {"reason": "wrong item"})
        s = self.call("get", "summary/").json()
        t = s["today"]
        self.assertEqual((t["total_paise"], t["bills"], t["cancelled"]), (21000, 1, 1))
        self.assertEqual((t["by_pay"]["cash"], t["by_pay"]["upi"]), (21000, 0))
        self.assertEqual(t["profit_paise"], 21000 - 1000 - 14000)   # 2 x 105 incl 5% GST: revenue 200 before GST, cost 140
        self.assertEqual(len(s["week"]), 7)
        self.assertEqual(s["best_sellers"][0]["name"], "Sesame 500 ml")
        self.assertEqual(len(s["recent"]), 2)


@override_settings(ROOT_URLCONF="dsp_sales.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record", CUSTOMERS_AUDIT_SINK="dsp_audit.django_app.sink.record")
class UdhaarTests(SalesCase):
    def customer(self, **kw):
        from dsp_customers.django_app import service as cs
        return cs.create_customer(None, {"name": "Ravi Kumar", "phone": "9876543210", **kw})

    def credit_sale(self, p, c, qty="2", **extra):
        return self.sell([(p, qty)], pay="credit", customer_id=str(c.id), **extra)

    def test_whole_bill_on_udhaar(self):
        p, c = self.product(), self.customer()
        r = self.credit_sale(p, c)
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()["invoice"]
        self.assertEqual((inv["pay_method"], inv["total_paise"], inv["credit_paise"], inv["paid_paise"], inv["change_paise"]), ("credit", 21000, 21000, 0, None))
        self.assertEqual((inv["customer_name"], inv["customer_phone"], inv["customer_id"]), ("Ravi Kumar", "9876543210", str(c.id)))
        c.refresh_from_db()
        self.assertEqual(c.balance_paise, 21000)
        e = c.entries.get()
        self.assertEqual((e.kind, e.amount_paise, e.ref, str(e.invoice_id)), ("sale", 21000, inv["number"], inv["id"]))

    def test_part_payment_now(self):
        p, c = self.product(), self.customer()
        inv = self.credit_sale(p, c, paid_now="50").json()["invoice"]
        self.assertEqual((inv["credit_paise"], inv["paid_paise"]), (16000, 5000))
        c.refresh_from_db()
        self.assertEqual(c.balance_paise, 16000)

    def test_refusals_and_nothing_is_saved(self):
        p, c = self.product(), self.customer(credit_limit_paise=10000)
        before = Invoice.objects.count()
        cases = [(self.sell([(p, "1")], pay="credit"), 400),                                           # no customer
                 (self.sell([(p, "1")], pay="credit", customer_id="not-an-id"), 400),
                 (self.credit_sale(p, c, "1", paid_now="105"), 400),                                  # paid in full: not udhaar
                 (self.credit_sale(p, c, "2"), 409)]                                                  # 210 owed > limit 100
        for resp, status in cases:
            self.assertEqual(resp.status_code, status, resp.content)
        self.assertEqual(self.credit_sale(p, c, "2").json()["code"], "CREDIT_LIMIT")
        self.assertEqual((Invoice.objects.count(), Product.objects.get(pk=p.pk).stock_milli), (before, 10000))   # no bill, stock untouched
        c.refresh_from_db()
        self.assertEqual(c.balance_paise, 0)
        c.is_active = False; c.save()
        self.assertEqual(self.credit_sale(p, c, "1").json()["code"], "CUSTOMER_HIDDEN")

    def test_credit_limit_counts_what_is_already_owed(self):
        p, c = self.product(), self.customer(credit_limit_paise=25000)
        self.assertEqual(self.credit_sale(p, c, "2").status_code, 201)                              # 210 of 250
        self.assertEqual(self.credit_sale(p, c, "1").status_code, 409)                              # +105 would be 315

    def test_cancelling_takes_the_udhaar_back(self):
        p, c = self.product(), self.customer()
        inv = self.credit_sale(p, c).json()["invoice"]
        r = self.call("post", f"cancel/{inv['id']}/", {"reason": "customer returned"})
        self.assertEqual(r.status_code, 200, r.content)
        c.refresh_from_db()
        self.assertEqual(c.balance_paise, 0)
        self.assertEqual([e.kind for e in c.entries.all()], ["sale_cancel", "sale"])
        self.assertEqual(self.call("post", f"cancel/{inv['id']}/", {"reason": "again"}).status_code, 409)
        c.refresh_from_db()
        self.assertEqual(c.balance_paise, 0)                                                         # not reversed twice

    def test_locked_plan_and_no_permission(self):
        p, c = self.product(), self.customer()
        with override_settings(SALES_FEATURE_CHECK="dsp_sales.tests.test_api.nothing"):
            r = self.credit_sale(p, c, "1")
        self.assertEqual((r.status_code, r.json()["code"]), (403, "FEATURE_LOCKED"))
        from dsp_sales.django_app import service
        with self.assertRaises(service.SalesError) as ctx:
            service.create_invoice(None, {"lines": [{"product_id": str(p.id), "qty": "1"}], "pay": "credit", "customer_id": str(c.id)}, can_credit=False)
        self.assertEqual(ctx.exception.code, "CREDIT_NOT_ALLOWED")

    def test_credit_bills_do_not_change_sold_or_profit(self):
        p, c = self.product(cost="70"), self.customer()
        self.credit_sale(p, c, "2")
        t = self.call("get", "summary/").json()["today"]
        self.assertEqual((t["total_paise"], t["by_pay"]["credit"], t["profit_paise"]), (21000, 21000, 6000))


def nothing(key):
    return False


class CustomerOnBillTests(SalesCase):
    def test_any_bill_can_carry_a_saved_customer_and_be_found_by_name_mobile_or_email(self):
        from dsp_customers.django_app import service as cs
        a = self.product()
        raj = cs.create_customer(None, {"name": "Raj Kumar", "phone": "9876543210", "email": "Raj@Example.com"})
        sam = cs.create_customer(None, {"name": "Sam", "phone": "9123456789"})
        self.assertEqual(raj.email, "raj@example.com")
        r = self.sell([(a, "1")], customer_id=str(raj.id))                                    # cash bill, not udhaar
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()["invoice"]
        self.assertEqual((inv["customer_name"], inv["customer_phone"], inv["customer_email"], inv["customer_id"], inv["credit_paise"]), ("Raj Kumar", "9876543210", "raj@example.com", str(raj.id), 0))
        self.sell([(a, "1")], customer_id=str(sam.id))
        self.sell([(a, "1")])                                                                  # a bill with no customer
        find = lambda q: [i["customer_name"] for i in self.call("get", f"invoices/?q={q}").json()["invoices"]]
        self.assertEqual(find("raj"), ["Raj Kumar"])
        self.assertEqual(find("98765"), ["Raj Kumar"])
        self.assertEqual(find("example.com"), ["Raj Kumar"])
        self.assertEqual(find("9123"), ["Sam"])
        raj.refresh_from_db()
        self.assertEqual(raj.balance_paise, 0)                                                  # a cash bill adds nothing to the account
        self.assertEqual(self.sell([(a, "1")], customer_id="not-a-customer").status_code, 400)
