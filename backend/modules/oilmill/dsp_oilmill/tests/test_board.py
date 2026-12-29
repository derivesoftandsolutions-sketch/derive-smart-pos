import json

from django.test import SimpleTestCase, TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_catalog.django_app.models import Product
from dsp_masters.django_app.models import Tax
from dsp_oilmill.core import RuleError, loose_quantity


class CoreCase(SimpleTestCase):
    def test_by_amount_rounds_down(self):
        # Rs.250 a litre; Rs.100 buys 0.4 l
        self.assertEqual(loose_quantity(25000, amount_paise=10000), {"qty_milli": 400, "total_paise": 10000})
        # Rs.233.33 a litre; Rs.100 buys 0.428 l (rounded down), which costs Rs.99.86, never more than Rs.100
        q = loose_quantity(23333, amount_paise=10000)
        self.assertEqual(q["qty_milli"], 428)
        self.assertLessEqual(q["total_paise"], 10000)

    def test_by_quantity(self):
        self.assertEqual(loose_quantity(25000, qty_milli=1500), {"qty_milli": 1500, "total_paise": 37500})

    def test_bad(self):
        for kw in ({}, {"qty_milli": 5, "amount_paise": 5}, {"qty_milli": 0}, {"amount_paise": -1}, {"qty_milli": 1.5}, {"amount_paise": 1}):
            with self.assertRaises(RuleError):
                loose_quantity(25000, **kw)
        with self.assertRaises(RuleError):
            loose_quantity(0, qty_milli=5)


@override_settings(ROOT_URLCONF="dsp_oilmill.tests.urls", OILMILL_AUDIT_SINK="", OILMILL_FEATURE_CHECK="", CATALOG_AUDIT_SINK="")
class ApiCase(TestCase):
    def setUp(self):
        tax = Tax.objects.filter(rate_bp=0).first() or Tax.objects.first()
        self.oil = catalog.create_product(None, {"name": "Groundnut oil", "price": "200", "tax_id": str(tax.id), "unit": "l", "stock": "20", "tax_inclusive": True})
        self.call("patch", "/api/oilmill/settings/", {"enabled": True})

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def board(self, rupees_paise=25000):
        r = self.call("post", "/api/oilmill/board/", {"product_id": str(self.oil.id), "price_paise": rupees_paise})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["price"]

    def test_board_price_keeps_history_and_updates_the_product(self):
        self.board(25000)
        b = self.board(26000)
        self.assertEqual((b["price_paise"], b["previous_paise"]), (26000, 25000))
        self.assertEqual(Product.objects.get(pk=self.oil.pk).price_paise, 26000)
        rows = self.call("get", "/api/oilmill/board/").json()["items"]
        self.assertEqual((len(rows), rows[0]["price_paise"], rows[0]["previous_paise"]), (1, 26000, 25000))
        h = self.call("get", f"/api/oilmill/board/{self.oil.id}/history/").json()["items"]
        self.assertEqual([x["price_paise"] for x in h], [26000, 25000])
        self.board(26000)       # same price again: nothing new is recorded
        self.assertEqual(len(self.call("get", f"/api/oilmill/board/{self.oil.id}/history/").json()["items"]), 2)
        for bad in (0, -5, 1.5):
            self.assertEqual(self.call("post", "/api/oilmill/board/", {"product_id": str(self.oil.id), "price_paise": bad}).status_code, 400)

    def test_loose_sale_is_off_until_the_owner_turns_it_on(self):
        self.board()
        q = {"product_id": str(self.oil.id), "amount_paise": 10000}
        r = self.call("post", "/api/oilmill/loose/quote/", q)
        self.assertEqual((r.status_code, r.json()["code"]), (409, "LOOSE_OFF"))
        self.call("patch", "/api/oilmill/settings/", {"loose_sale": True})
        r = self.call("post", "/api/oilmill/loose/quote/", q)
        self.assertEqual((r.status_code, r.json()["qty_milli"], r.json()["total_paise"]), (200, 400, 10000))
        self.assertEqual(self.call("post", "/api/oilmill/loose/quote/", {"product_id": str(self.oil.id), "qty_milli": 1500}).json()["total_paise"], 37500)
        self.call("patch", "/api/oilmill/settings/", {"loose_sale": False})      # switched off again
        self.assertEqual(self.call("post", "/api/oilmill/loose/quote/", q).status_code, 409)

    def test_loose_needs_a_board_price_and_stock(self):
        self.call("patch", "/api/oilmill/settings/", {"loose_sale": True})
        self.assertEqual(self.call("post", "/api/oilmill/loose/quote/", {"product_id": str(self.oil.id), "qty_milli": 500}).json()["code"], "NO_BOARD_PRICE")
        self.board()
        r = self.call("post", "/api/oilmill/loose/quote/", {"product_id": str(self.oil.id), "qty_milli": 25_000})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "LOW_STOCK"))
        self.assertEqual(self.call("post", "/api/oilmill/loose/quote/", {"product_id": str(self.oil.id)}).status_code, 400)

    def test_report(self):
        from dsp_oilmill.django_app import service
        seed = catalog.create_product(None, {"name": "Seed", "price": "60", "unit": "kg", "stock": "500", "tax_inclusive": True})
        service.create_batch(None, {"seed_product_id": str(seed.id), "oil_product_id": str(self.oil.id), "seed_milli": 100_000, "seed_cost_paise": 1_000_000, "oil_milli": 40_000})
        r = self.call("get", "/api/oilmill/report/").json()
        self.assertEqual((r["pressing"]["batches"], r["pressing"]["yield_bp"], r["pressing"]["oil_milli"]), (1, 4000, 40_000))
        self.assertEqual(r["job_work"]["jobs"], 0)
        self.assertEqual(self.call("get", "/api/oilmill/report/?from=2026-12-31&to=2026-01-01").status_code, 400)
        self.assertEqual(self.call("get", "/api/oilmill/report/?from=nope").status_code, 400)
