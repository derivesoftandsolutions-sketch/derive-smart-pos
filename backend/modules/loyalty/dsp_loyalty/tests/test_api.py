import json

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_customers.django_app import service as customers
from dsp_loyalty.django_app import service
from dsp_masters.django_app.models import Tax


@override_settings(ROOT_URLCONF="dsp_loyalty.tests.urls", SALES_LOYALTY="config.loyalty_glue", LOYALTY_AUDIT_SINK="dsp_audit.django_app.sink.record",
                   SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class LoyaltyCase(TestCase):
    def setUp(self):
        tax = Tax.objects.get(rate_bp=0) if Tax.objects.filter(rate_bp=0).exists() else Tax.objects.first()
        self.p = catalog.create_product(None, {"name": "Oil 1 l", "price": "500", "tax_id": str(tax.id), "unit": "pcs", "stock": "100", "tax_inclusive": True})
        self.c = customers.create_customer(None, {"name": "Asha", "phone": "9876543210"})

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def settings(self, **kw):
        r = self.call("patch", "/api/loyalty/settings/", {"enabled": True, **kw})
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def bill(self, qty="3", **extra):
        return self.call("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": qty}], "pay": "cash", "customer_id": str(self.c.id), **extra})


class FlowTests(LoyaltyCase):
    def test_off_by_default_earns_nothing(self):
        r = self.bill()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["invoice"]["loyalty"], {})
        self.assertEqual(service.balance(self.c.id), 0)

    def test_earn_redeem_and_cancel(self):
        self.settings(earn_per_100=1, point_value_paise=100, min_redeem=10, max_redeem_bp=5000)
        inv = self.bill("3").json()["invoice"]                                  # Rs.1500 -> 15 points
        self.assertEqual((inv["loyalty"]["earned"], inv["loyalty"]["balance"]), (15, 15))
        self.assertEqual(self.call("get", f"/api/loyalty/customers/{self.c.id}/").json()["balance"], 15)
        self.call("post", f"/api/loyalty/customers/{self.c.id}/adjust/", {"points": 85, "note": "Welcome bonus"})
        self.assertEqual(service.balance(self.c.id), 100)
        r = self.bill("2", redeem_points=40)                                      # Rs.1000 bill, 40 points = Rs.40 off
        self.assertEqual(r.status_code, 201, r.content)
        inv2 = r.json()["invoice"]
        self.assertEqual((inv2["total_paise"], inv2["discount_paise"]), (96_000, 4_000))
        self.assertEqual((inv2["loyalty"]["redeemed"], inv2["loyalty"]["discount_paise"], inv2["loyalty"]["earned"]), (40, 4_000, 9))
        self.assertEqual(service.balance(self.c.id), 100 - 40 + 9)
        c = self.call("post", f"/api/sales/cancel/{inv2["id"]}/", {"reason": "customer changed mind"})
        self.assertEqual(c.status_code, 200, c.content)
        self.assertEqual(service.balance(self.c.id), 100)                         # used points back, earned points gone
        self.call("post", f"/api/sales/cancel/{inv2["id"]}/", {"reason": "again please"})
        self.assertEqual(service.balance(self.c.id), 100)                         # never reversed twice

    def test_redeem_rules(self):
        self.settings(min_redeem=50, max_redeem_bp=5000)
        service.adjust(None, self.c.id, {"points": 300, "note": "start"})
        for pts, code in ((20, "POINTS_TOO_FEW"), (400, "NOT_ENOUGH_POINTS"), (300, "POINTS_TOO_MANY")):
            r = self.bill("1", redeem_points=pts)                                  # Rs.500 bill: at most 50% = 250 points
            self.assertEqual((r.status_code, r.json()["code"]), (409, code), (pts, r.content))
        self.assertEqual(self.bill("1", redeem_points=250).status_code, 201)
        walk_in = self.call("post", "/api/sales/invoices/", {"lines": [{"product_id": str(self.p.id), "qty": "1"}], "pay": "cash", "redeem_points": 50})
        self.assertEqual(walk_in.json()["code"], "NO_CUSTOMER")

    def test_settings_validation_and_adjust_floor(self):
        self.assertEqual(self.call("patch", "/api/loyalty/settings/", {"earn_per_100": "x"}).status_code, 400)
        self.assertEqual(self.call("patch", "/api/loyalty/settings/", {"point_value_paise": 0}).status_code, 400)
        r = self.call("post", f"/api/loyalty/customers/{self.c.id}/adjust/", {"points": -5, "note": "oops"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(service.balance(self.c.id), 0)
        self.assertEqual(self.call("post", f"/api/loyalty/customers/{self.c.id}/adjust/", {"points": 5}).status_code, 400)
