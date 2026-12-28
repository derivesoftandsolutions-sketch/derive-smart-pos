import datetime as dt
import json

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_customers.django_app import service as customers
from dsp_customers.django_app.models import Customer
from dsp_giftcards.django_app import service
from dsp_giftcards.django_app.models import Card
from dsp_masters.django_app.models import Tax


@override_settings(ROOT_URLCONF="dsp_giftcards.tests.urls", GIFTCARDS_AUDIT_SINK="", GIFTCARDS_FEATURE_CHECK="", SALES_GIFTCARDS="config.giftcard_glue", RETURNS_GIFTCARDS="config.giftcard_glue",
                   SALES_AUDIT_SINK="", RETURNS_AUDIT_SINK="", CATALOG_AUDIT_SINK="", CUSTOMERS_AUDIT_SINK="")
class GiftCase(TestCase):
    def setUp(self):
        tax = Tax.objects.filter(rate_bp=0).first() or Tax.objects.first()
        self.p = catalog.create_product(None, {"name": "Oil 1 l", "price": "500", "tax_id": str(tax.id), "unit": "pcs", "stock": "100", "tax_inclusive": True})

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def on(self, **kw):
        r = self.call("patch", "/api/giftcards/settings/", {"enabled": True, **kw})
        self.assertEqual(r.status_code, 200, r.content)

    def sell(self, amount=100000, method="cash", **kw):
        r = self.call("post", "/api/giftcards/cards/", {"amount_paise": amount, "method": method, **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["card"]

    def bill(self, qty="1", **extra):
        return self.call("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": qty}], "pay": "cash", **extra})

    def balance(self, card):
        return Card.objects.get(pk=card["id"]).balance_paise


class SettingsAndIssueTests(GiftCase):
    def test_off_by_default_nothing_works(self):
        self.assertFalse(self.call("get", "/api/giftcards/settings/").json()["enabled"])
        r = self.call("post", "/api/giftcards/cards/", {"amount_paise": 50000, "method": "cash"})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "OFF"))

    def test_issue(self):
        self.on(validity_months=6)
        c = self.sell(150000, "upi", buyer_name="Asha", buyer_phone="98765 43210")
        self.assertEqual((c["initial_paise"], c["balance_paise"], c["state"], c["buyer_phone"]), (150000, 150000, "active", "9876543210"))
        self.assertEqual(len(c["code"]), 10)
        from dsp_giftcards.core import add_months
        self.assertEqual(c["expires_on"], add_months(dt.date.today(), 6).isoformat())
        d = self.call("get", f"/api/giftcards/cards/{c['id']}/").json()
        self.assertEqual([(e["kind"], e["amount_paise"], e["method"]) for e in d["entries"]], [("issue", 150000, "upi")])

    def test_never_ending_card(self):
        self.on(validity_months=0)
        self.assertIsNone(self.sell()["expires_on"])

    def test_bad_input(self):
        self.on()
        for body in ({"amount_paise": 50, "method": "cash"}, {"amount_paise": 50000, "method": "wallet"}, {"amount_paise": "500", "method": "cash"}, {"method": "cash"}):
            self.assertEqual(self.call("post", "/api/giftcards/cards/", body).status_code, 400, body)
        for body in ({"enabled": "yes"}, {"validity_months": -1}, {"validity_months": 500}):
            self.assertEqual(self.call("patch", "/api/giftcards/settings/", body).status_code, 400, body)

    def test_lookup(self):
        self.on()
        c = self.sell(30000)
        got = self.call("get", f"/api/giftcards/lookup/?code={c['code'].lower()[:4]}-{c['code'][4:]}").json()["card"]
        self.assertEqual(got["balance_paise"], 30000)
        self.assertEqual(self.call("get", "/api/giftcards/lookup/?code=ZZZZZZZZ").status_code, 404)

    def test_list_and_outstanding(self):
        self.on()
        a, b = self.sell(10000), self.sell(20000, buyer_name="Ravi")
        r = self.call("get", "/api/giftcards/cards/").json()
        self.assertEqual((r["total"], r["outstanding_paise"]), (2, 30000))
        self.assertEqual(self.call("get", "/api/giftcards/cards/?q=ravi").json()["total"], 1)
        self.assertEqual(self.call("get", "/api/giftcards/cards/?state=empty").json()["total"], 0)

    def test_locked_plan(self):
        with override_settings(GIFTCARDS_FEATURE_CHECK="dsp_giftcards.tests.test_api.deny"):
            r = self.call("patch", "/api/giftcards/settings/", {"enabled": True})
            self.assertEqual((r.status_code, r.json()["code"]), (403, "FEATURE_LOCKED"))


class SpendTests(GiftCase):
    def setUp(self):
        super().setUp()
        self.on()
        self.card = self.sell(100000)                  # Rs.1000

    def test_pay_a_whole_bill(self):
        r = self.bill("1", pay="giftcard", gift={"code": self.card["code"]})                          # Rs.500
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()["invoice"]
        self.assertEqual((inv["pay_method"], inv["gift_paise"], inv["gift_code"]), ("giftcard", 50000, self.card["code"]))
        self.assertEqual(self.balance(self.card), 50000)

    def test_part_gift_card_rest_in_cash(self):
        r = self.bill("3", pay="cash", gift={"code": self.card["code"], "amount_paise": 100000}, cash_given="600")    # Rs.1500: 1000 card + 500 cash
        inv = r.json()["invoice"]
        self.assertEqual((inv["gift_paise"], inv["pay_method"], inv["change_paise"]), (100000, "cash", 10000))
        self.assertEqual(self.balance(self.card), 0)

    def test_gift_card_and_store_credit_together(self):
        c = customers.create_customer(None, {"name": "Meena", "phone": "9876500001"})
        customers.receive_payment(None, Customer.objects.get(pk=c.pk), {"amount_paise": 20000, "method": "cash"})
        r = self.bill("3", pay="upi", customer_id=str(c.id), wallet_paise=20000, gift={"code": self.card["code"], "amount_paise": 50000})     # 1500 = 200 + 500 + 800
        inv = r.json()["invoice"]
        self.assertEqual((inv["wallet_paise"], inv["gift_paise"], inv["pay_method"]), (20000, 50000, "upi"))
        self.assertEqual((self.balance(self.card), Customer.objects.get(pk=c.pk).balance_paise), (50000, 0))

    def test_refusals_change_nothing(self):
        for gift, code in (({"code": "ZZZZZZZZ"}, "NOT_FOUND"), ({"code": self.card["code"], "amount_paise": 120000}, "NOT_ENOUGH"), ({"code": ""}, "BAD_GIFT")):
            r = self.bill("3", pay="cash", gift=gift)
            self.assertEqual(r.json()["code"], code, gift)
        self.assertEqual(self.balance(self.card), 100000)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock_milli, 100000)                                                   # no stock moved either
        self.assertEqual(self.bill("1", pay="giftcard").json()["code"], "BAD_GIFT")

    def test_expired_and_void_cards_do_not_pay(self):
        Card.objects.filter(pk=self.card["id"]).update(expires_on=dt.date.today() - dt.timedelta(days=1))
        self.assertEqual(self.bill("1", pay="giftcard", gift={"code": self.card["code"]}).json()["code"], "EXPIRED")
        other = self.sell(100000)
        self.call("post", f"/api/giftcards/cards/{other['id']}/void/", {"reason": "lost card"})
        self.assertEqual(self.bill("1", pay="giftcard", gift={"code": other["code"]}).json()["code"], "VOID")

    def test_cancel_gives_the_money_back_once(self):
        inv = self.bill("1", pay="giftcard", gift={"code": self.card["code"]}).json()["invoice"]
        self.assertEqual(self.call("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "wrong bill"}).status_code, 200)
        self.assertEqual(self.balance(self.card), 100000)
        self.call("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "again please"})
        self.assertEqual(self.balance(self.card), 100000)

    def test_return_puts_the_money_back_on_the_card(self):
        from dsp_sales.django_app.models import InvoiceLine
        inv = self.bill("2", pay="giftcard", gift={"code": self.card["code"]}).json()["invoice"]       # Rs.1000, the whole card
        line = InvoiceLine.objects.get(invoice__number=inv["number"])
        r = self.call("post", "/api/returns/returns/", {"invoice_id": inv["id"], "reason": "changed mind", "refund_method": "cash", "items": [{"line_id": line.id, "qty": "1"}]})
        self.assertEqual(r.status_code, 201, r.content)
        ret = r.json()["return"]
        self.assertEqual((ret["gift_back_paise"], ret["refund_paise"]), (50000, 0))
        self.assertEqual(self.balance(self.card), 50000)
        self.call("post", "/api/returns/returns/", {"invoice_id": inv["id"], "reason": "the rest", "refund_method": "cash", "items": [{"line_id": line.id, "qty": "1"}]})
        self.assertEqual(self.balance(self.card), 100000)
        c = self.call("post", f"/api/sales/cancel/{inv['id']}/", {"reason": "after returns"})            # nothing left to give back
        self.assertEqual(self.balance(self.card), 100000)

    def test_two_bills_cannot_spend_the_same_money(self):
        self.assertEqual(self.bill("2", pay="giftcard", gift={"code": self.card["code"]}).status_code, 201)
        self.assertEqual(self.bill("1", pay="giftcard", gift={"code": self.card["code"]}).json()["code"], "NOT_ENOUGH")


class ManagerTests(GiftCase):
    def setUp(self):
        super().setUp()
        self.on()
        self.card = self.sell(100000)

    def test_void_with_and_without_refund(self):
        r = self.call("post", f"/api/giftcards/cards/{self.card['id']}/void/", {"reason": "sold by mistake", "refund_method": "cash"})
        d = r.json()
        self.assertEqual((d["card"]["state"], d["card"]["balance_paise"]), ("void", 0))
        self.assertEqual((d["entries"][0]["kind"], d["entries"][0]["amount_paise"], d["entries"][0]["method"]), ("void", -100000, "cash"))
        self.assertEqual(self.call("post", f"/api/giftcards/cards/{self.card['id']}/void/", {"reason": "again please"}).json()["code"], "ALREADY_VOID")
        self.assertEqual(self.call("post", f"/api/giftcards/cards/{self.sell()['id']}/void/", {"reason": "x"}).json()["code"], "BAD_REASON")

    def test_adjust_extend(self):
        r = self.call("post", f"/api/giftcards/cards/{self.card['id']}/adjust/", {"amount_paise": -2500, "note": "typing error at sale"})
        self.assertEqual(r.json()["card"]["balance_paise"], 97500)
        r = self.call("post", f"/api/giftcards/cards/{self.card['id']}/adjust/", {"amount_paise": -20000000, "note": "too much"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "BAD_AMOUNT"))
        r = self.call("post", f"/api/giftcards/cards/{self.card['id']}/adjust/", {"amount_paise": -200000, "note": "more than is left"})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "NOT_ENOUGH"))
        self.assertEqual(self.balance(self.card), 97500)
        r = self.call("post", f"/api/giftcards/cards/{self.card['id']}/extend/", {"expires_on": "2030-01-31"})
        self.assertEqual(r.json()["card"]["expires_on"], "2030-01-31")
        self.assertEqual(self.call("post", f"/api/giftcards/cards/{self.card['id']}/extend/", {"expires_on": "soon"}).status_code, 400)

    def test_shift_counts_card_sales_and_refunds(self):
        from datetime import timedelta

        from django.utils import timezone

        from dsp_giftcards.django_app.models import Entry
        from dsp_shifts.django_app import figures
        Entry.objects.update(by="till@x.com")
        self.call("post", f"/api/giftcards/cards/{self.card['id']}/void/", {"reason": "sold by mistake", "refund_method": "cash"})
        Entry.objects.filter(kind="void").update(by="till@x.com")
        start = timezone.now() - timedelta(hours=1)
        f = figures.collect("u1", "till@x.com", start, None)
        self.assertEqual((f["gift_sold"]["cash"], f["gift_refunded"]["cash"], f["payments"]["cash"]), (100000, 100000, 0))      # kept apart from udhaar payments
        from dsp_shifts.django_app import service as shifts
        from dsp_shifts.django_app.models import Shift
        sh = Shift.objects.create(user_id="u1", user_name="till@x.com", opening_paise=50000, opened_at=start)
        self.assertEqual(shifts._compute(sh, None)["expected_paise"], 50000)                  # sold 1000 in cash and gave 1000 back: the drawer is where it started


def deny(_key):
    return False
