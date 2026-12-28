import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app import service as catalog
from dsp_customers.django_app import service as customers
from dsp_customers.django_app.models import Customer
from dsp_masters.django_app.models import Tax
from dsp_returns.django_app.models import SalesReturn


@override_settings(ROOT_URLCONF="dsp_returns.tests.urls", RETURNS_AUDIT_SINK="dsp_audit.django_app.sink.record", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record",
                   CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class ReturnsCase(TestCase):
    def api(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def product(self, **kw):
        tax = Tax.objects.get(rate_bp=500)
        return catalog.create_product(None, {"name": "Sesame 500 ml", "price": "105", "tax_id": str(tax.id), "unit": "pcs", "stock": "10", **kw})

    def bill(self, items, **extra):
        r = self.api("post", "/api/sales/invoices/", {"lines": [{"product_id": str(p.id), "qty": q} for p, q in items], "pay": "cash", **extra})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["invoice"]

    def give_back(self, inv, items, **extra):
        lines = {l["name"]: l for l in inv["lines"]}
        body = {"invoice_id": inv["id"], "reason": "customer changed mind", "refund_method": "cash", **extra,
                "items": [{"line_id": self.line_id(inv["number"], name), "qty": q} for name, q in items]}
        return self.api("post", "/api/returns/returns/", body)

    def line_id(self, number, name):
        from dsp_sales.django_app.models import InvoiceLine
        return InvoiceLine.objects.get(invoice__number=number, name=name).id


class MakeReturnTests(ReturnsCase):
    def test_partial_return_restocks_and_refunds(self):
        p = self.product()
        inv = self.bill([(p, "4")])
        r = self.give_back(inv, [("Sesame 500 ml", "1")])
        self.assertEqual(r.status_code, 201, r.content)
        ret = r.json()["return"]
        self.assertEqual((ret["number"], ret["invoice_number"], ret["total_paise"], ret["refund_paise"], ret["dues_paise"]), ("CN00001", inv["number"], 10500, 10500, 0))
        p.refresh_from_db()
        self.assertEqual(p.stock_milli, 7000)      # 10 - 4 + 1
        self.assertTrue(AuditEntry.objects.filter(action="return.created").exists())

    def test_cannot_return_more_than_sold_over_several_returns(self):
        p = self.product()
        inv = self.bill([(p, "2")])
        self.assertEqual(self.give_back(inv, [("Sesame 500 ml", "1")]).status_code, 201)
        self.assertEqual(self.give_back(inv, [("Sesame 500 ml", "1")]).status_code, 201)
        r = self.give_back(inv, [("Sesame 500 ml", "1")])
        self.assertEqual((r.status_code, r.json()["code"]), (409, "TOO_MANY"))
        total = sum(x.total_paise for x in SalesReturn.objects.all())
        self.assertEqual(total, inv["total_paise"])       # the credit notes add up to the bill, to the paisa

    def test_damaged_goods_do_not_go_back_on_the_shelf(self):
        p = self.product()
        inv = self.bill([(p, "2")])
        lid = self.line_id(inv["number"], "Sesame 500 ml")
        r = self.api("post", "/api/returns/returns/", {"invoice_id": inv["id"], "reason": "leaking", "refund_method": "upi", "items": [{"line_id": lid, "qty": "1", "restock": False}]})
        self.assertEqual(r.status_code, 201, r.content)
        p.refresh_from_db()
        self.assertEqual(p.stock_milli, 8000)

    def test_cancelled_bill_and_bad_input(self):
        p = self.product()
        inv = self.bill([(p, "1")])
        lid = self.line_id(inv["number"], "Sesame 500 ml")
        base = {"invoice_id": inv["id"], "reason": "wrong item", "refund_method": "cash", "items": [{"line_id": lid, "qty": "1"}]}
        for patch, code in (({"reason": "x"}, "BAD_REASON"), ({"refund_method": "gold"}, "BAD_METHOD"), ({"refund_method": ""}, "NEED_METHOD"),
                            ({"items": []}, "NO_ITEMS"), ({"items": [{"line_id": 999999, "qty": "1"}]}, "BAD_ITEM"), ({"items": [{"line_id": lid, "qty": "0"}]}, "BAD_QTY")):
            r = self.api("post", "/api/returns/returns/", {**base, **patch})
            self.assertEqual((r.status_code, r.json()["code"]), (400, code), (patch, r.content))
        self.api("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "mistake"})
        r = self.api("post", "/api/returns/returns/", base)
        self.assertEqual((r.status_code, r.json()["code"]), (409, "CANCELLED"))

    def test_return_window(self):
        from datetime import timedelta
        from django.utils import timezone
        from dsp_sales.django_app.models import Invoice
        p = self.product()
        inv = self.bill([(p, "1")])
        Invoice.objects.filter(pk=inv["id"]).update(created_at=timezone.now() - timedelta(days=40))
        r = self.give_back(inv, [("Sesame 500 ml", "1")])
        self.assertEqual((r.status_code, r.json()["code"]), (409, "TOO_OLD"))
        self.assertEqual(self.api("patch", "/api/returns/settings/", {"return_days": 0}).json()["return_days"], 0)
        self.assertEqual(self.give_back(inv, [("Sesame 500 ml", "1")]).status_code, 201)
        self.assertEqual(self.api("patch", "/api/returns/settings/", {"return_days": "abc"}).status_code, 400)


class DuesTests(ReturnsCase):
    def owing(self):
        c = customers.create_customer(None, {"name": "Ravi", "phone": "9876543210"})
        p = self.product()
        inv = self.bill([(p, "2")], pay="credit", customer_id=str(c.id))
        return c, p, inv

    def test_udhaar_bill_return_reduces_dues_first(self):
        c, p, inv = self.owing()
        self.assertEqual(Customer.objects.get(pk=c.pk).balance_paise, inv["total_paise"])
        r = self.give_back(inv, [("Sesame 500 ml", "1")], refund_method="")
        self.assertEqual(r.status_code, 201, r.content)
        ret = r.json()["return"]
        self.assertEqual((ret["dues_paise"], ret["refund_paise"], ret["refund_method"]), (10500, 0, ""))
        self.assertEqual(Customer.objects.get(pk=c.pk).balance_paise, inv["total_paise"] - 10500)

    def test_paid_part_is_refunded_when_dues_are_smaller(self):
        c, p, inv = self.owing()
        customers.receive_payment(None, Customer.objects.get(pk=c.pk), {"amount_paise": 15000, "method": "cash"})     # owes 6000 now
        r = self.give_back(inv, [("Sesame 500 ml", "2")])
        ret = r.json()["return"]
        self.assertEqual((ret["dues_paise"], ret["refund_paise"]), (6000, 15000))
        self.assertEqual(Customer.objects.get(pk=c.pk).balance_paise, 0)


class ReadTests(ReturnsCase):
    def test_lookup_and_list(self):
        p = self.product()
        inv = self.bill([(p, "3")])
        self.give_back(inv, [("Sesame 500 ml", "1")])
        got = self.api("get", f"/api/returns/lookup/?number={inv['number'].lower()}").json()
        line = got["bill"]["lines"][0]
        self.assertEqual((got["bill"]["can_return"], line["left"], line["returned"]), (True, "2", "1"))
        self.assertEqual(len(got["returns"]), 1)
        self.assertEqual(self.api("get", "/api/returns/lookup/?number=NOPE").status_code, 404)
        listed = self.api("get", "/api/returns/returns/?q=CN0000").json()
        self.assertEqual(listed["total"], 1)
        one = self.api("get", f"/api/returns/returns/{listed['returns'][0]['id']}/").json()["return"]
        self.assertEqual(one["lines"][0]["qty"], "1")


class StoreCreditTests(ReturnsCase):
    """Store credit = the customer's advance balance (negative balance). It can pay a bill and receive a refund."""

    def setUp(self):
        self.c = customers.create_customer(None, {"name": "Meena", "phone": "9876500001"})
        self.p = self.product()

    def balance(self):
        return Customer.objects.get(pk=self.c.pk).balance_paise

    def deposit(self, paise):
        customers.receive_payment(None, Customer.objects.get(pk=self.c.pk), {"amount_paise": paise, "method": "cash"})

    def test_refund_to_store_credit_adds_advance(self):
        inv = self.bill([(self.p, "2")], customer_id=str(self.c.id))
        r = self.give_back(inv, [("Sesame 500 ml", "1")], refund_method="credit")
        self.assertEqual(r.status_code, 201, r.content)
        ret = r.json()["return"]
        self.assertEqual((ret["refund_method"], ret["refund_paise"]), ("credit", 10500))
        self.assertEqual(self.balance(), -10500)

    def test_store_credit_refund_needs_a_customer(self):
        inv = self.bill([(self.p, "1")])
        r = self.give_back(inv, [("Sesame 500 ml", "1")], refund_method="credit")
        self.assertEqual((r.status_code, r.json()["code"]), (400, "NEED_CUSTOMER"))

    def test_pay_with_store_credit(self):
        self.deposit(30000)
        self.assertEqual(self.balance(), -30000)
        inv = self.bill([(self.p, "2")], pay="wallet", customer_id=str(self.c.id))
        self.assertEqual((inv["pay_method"], inv["total_paise"]), ("wallet", 21000))
        self.assertEqual(self.balance(), -9000)

    def test_not_enough_store_credit_is_refused_and_nothing_changes(self):
        self.deposit(5000)
        r = self.api("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": "1"}], "pay": "wallet", "customer_id": str(self.c.id)})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "NO_CREDIT"))
        self.assertEqual(self.balance(), -5000)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock_milli, 10000)

    def test_store_credit_needs_a_customer(self):
        r = self.api("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": "1"}], "pay": "wallet"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "BAD_CUSTOMER"))

    def test_cancel_gives_the_credit_back(self):
        self.deposit(30000)
        inv = self.bill([(self.p, "2")], pay="wallet", customer_id=str(self.c.id))
        r = self.api("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "wrong item"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.balance(), -30000)

    def test_return_of_a_wallet_bill_goes_back_to_store_credit(self):
        self.deposit(30000)
        inv = self.bill([(self.p, "2")], pay="wallet", customer_id=str(self.c.id))
        r = self.give_back(inv, [("Sesame 500 ml", "1")], refund_method="cash")     # even if cash is chosen, it was not paid in cash
        ret = r.json()["return"]
        self.assertEqual((ret["refund_method"], ret["refund_paise"], ret["wallet_back_paise"]), ("", 0, 10500))     # nothing paid in cash, so nothing goes back in cash
        self.assertEqual(self.balance(), -19500)


class PartPaymentTests(ReturnsCase):
    """A bill paid partly from store credit and the rest in cash, UPI or card."""

    def setUp(self):
        self.c = customers.create_customer(None, {"name": "Meena", "phone": "9876500001"})
        self.p = self.product()                               # Rs.105 each

    def balance(self):
        return Customer.objects.get(pk=self.c.pk).balance_paise

    def deposit(self, paise):
        customers.receive_payment(None, Customer.objects.get(pk=self.c.pk), {"amount_paise": paise, "method": "cash"})

    def make(self, qty="4", **extra):
        body = {"lines": [{"product_id": str(self.p.id), "qty": qty}], "customer_id": str(self.c.id), **extra}
        return self.api("post", "/api/sales/invoices/", body)

    def test_part_credit_and_rest_in_cash(self):
        self.deposit(10000)
        r = self.make("4", pay="cash", wallet_paise=10000, cash_given="400")         # Rs.420 bill: Rs.100 from credit, Rs.320 cash
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()["invoice"]
        self.assertEqual((inv["total_paise"], inv["wallet_paise"], inv["pay_method"], inv["change_paise"]), (42000, 10000, "cash", 8000))
        self.assertEqual(self.balance(), 0)

    def test_cash_short_counts_only_what_is_left_to_pay(self):
        self.deposit(10000)
        self.assertEqual(self.make("4", pay="cash", wallet_paise=10000, cash_given="300").json()["code"], "CASH_SHORT")
        self.assertEqual(self.balance(), -10000)                                      # nothing was taken

    def test_not_enough_credit_for_the_part(self):
        self.deposit(5000)
        r = self.make("4", pay="cash", wallet_paise=10000)
        self.assertEqual((r.status_code, r.json()["code"]), (409, "NO_CREDIT"))

    def test_credit_for_the_whole_bill_becomes_a_wallet_bill(self):
        self.deposit(50000)
        inv = self.make("4", pay="cash", wallet_paise=42000).json()["invoice"]
        self.assertEqual((inv["pay_method"], inv["wallet_paise"]), ("wallet", 42000))

    def test_more_than_the_bill_and_missing_customer(self):
        self.deposit(90000)
        self.assertEqual(self.make("1", pay="cash", wallet_paise=99999).json()["code"], "TOO_MUCH")
        r = self.api("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": "1"}], "pay": "cash", "wallet_paise": 1000})
        self.assertEqual(r.json()["code"], "BAD_CUSTOMER")
        self.assertEqual(self.make("4", pay="wallet", wallet_paise=1000).json()["code"], "BAD_PAYMENT")      # the rest needs a way to pay

    def test_part_credit_part_udhaar(self):
        self.deposit(10000)
        r = self.make("4", pay="credit", wallet_paise=10000, paid_now="120")          # Rs.420: 100 credit + 120 now + 200 on udhaar
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()["invoice"]
        self.assertEqual((inv["credit_paise"], inv["wallet_paise"]), (20000, 10000))
        self.assertEqual(self.balance(), 20000)                                         # the credit was used up, the udhaar is owed

    def test_cancel_gives_back_only_the_credit_part(self):
        self.deposit(10000)
        inv = self.make("4", pay="cash", wallet_paise=10000, cash_given="320").json()["invoice"]
        self.assertEqual(self.api("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "wrong bill"}).status_code, 200)
        self.assertEqual(self.balance(), -10000)

    def test_return_splits_between_credit_and_cash_in_proportion(self):
        self.deposit(10000)
        inv = self.make("4", pay="cash", wallet_paise=10000, cash_given="320").json()["invoice"]    # Rs.420: 100 credit (23.8%), 320 cash
        r = self.give_back(inv, [("Sesame 500 ml", "2")], refund_method="cash")                       # Rs.210 back
        ret = r.json()["return"]
        self.assertEqual((ret["wallet_back_paise"], ret["refund_paise"], ret["refund_method"]), (5000, 16000, "cash"))
        self.assertEqual(self.balance(), -5000)
        r = self.give_back(inv, [("Sesame 500 ml", "2")], refund_method="cash")
        ret = r.json()["return"]
        self.assertEqual((ret["wallet_back_paise"], ret["refund_paise"]), (5000, 16000))
        self.assertEqual(self.balance(), -10000)                                                      # all the credit is back, never more

    def test_shift_cash_leaves_out_the_credit_part(self):
        from datetime import timedelta

        from django.utils import timezone

        from dsp_sales.django_app.models import Invoice
        from dsp_shifts.django_app import figures
        self.deposit(10000)
        inv = self.make("4", pay="cash", wallet_paise=10000, cash_given="320").json()["invoice"]
        Invoice.objects.filter(pk=inv["id"]).update(cashier_id="u1")
        f = figures.collect("u1", "", timezone.now() - timedelta(hours=1), None)
        self.assertEqual((f["sales"]["cash"], f["bills_total_paise"]), (32000, 42000))      # Rs.320 in the till; the Rs.100 never was
        self.api("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "wrong bill"})
        Invoice.objects.filter(pk=inv["id"]).update(cashier_id="u1")
        f = figures.collect("u1", "", timezone.now() - timedelta(hours=1), None)
        self.assertEqual(f["cancelled"]["cash"], 32000)                                      # only the cash part is given back
