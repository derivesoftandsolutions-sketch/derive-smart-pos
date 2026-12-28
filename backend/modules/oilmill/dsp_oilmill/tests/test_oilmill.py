import json

from django.test import SimpleTestCase, TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_catalog.django_app.models import Product
from dsp_masters.django_app.models import Tax
from dsp_oilmill.core import RuleError, batch_number, figures, positive_milli
from dsp_oilmill.django_app import service
from dsp_oilmill.django_app.models import Batch


class CoreCase(SimpleTestCase):
    def test_figures(self):
        # 100 kg seed cost Rs.10,000; 35 l oil, 60 kg cake worth Rs.30/kg -> oil cost 10000-1800 = Rs.8,200 -> Rs.234.28/l
        f = figures(100_000, 1_000_000, 35_000, 60_000, 3000)
        self.assertEqual(f["yield_bp"], 3500)
        self.assertEqual(f["cake_value_paise"], 180_000)
        self.assertEqual(f["oil_cost_paise"], 820_000)
        self.assertEqual(f["oil_unit_paise"], 23428)
        self.assertEqual(f["seed_per_unit_milli"], 2857)
        self.assertEqual(f["wastage_milli"], 5000)

    def test_cake_worth_more_than_seed_cannot_go_negative(self):
        self.assertEqual(figures(1000, 100, 500, 400, 999999)["oil_cost_paise"], 0)

    def test_number_and_quantities(self):
        import datetime
        self.assertEqual(batch_number("Groundnut Oil", datetime.date(2026, 12, 28), 3), "GR-281226-003")
        for bad in (0, -1, 1.5, "2", True):
            with self.assertRaises(RuleError):
                positive_milli(bad, "x")


@override_settings(ROOT_URLCONF="dsp_oilmill.tests.urls", OILMILL_AUDIT_SINK="", OILMILL_FEATURE_CHECK="", CATALOG_AUDIT_SINK="")
class ApiCase(TestCase):
    def setUp(self):
        tax = Tax.objects.filter(rate_bp=0).first() or Tax.objects.first()

        def mk(name, unit, stock="0"):
            return catalog.create_product(None, {"name": name, "price": "100", "tax_id": str(tax.id), "unit": unit, "stock": stock, "tax_inclusive": True})
        self.seed, self.oil, self.cake = mk("Groundnut seed", "kg", "500"), mk("Groundnut oil", "l"), mk("Groundnut cake", "kg")

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def on(self, **kw):
        self.assertEqual(self.call("patch", "/api/oilmill/settings/", {"enabled": True, **kw}).status_code, 200)

    def body(self, **kw):
        return {"seed_product_id": str(self.seed.id), "oil_product_id": str(self.oil.id), "cake_product_id": str(self.cake.id), "vendor_name": "Ravi",
                "seed_milli": 100_000, "seed_cost_paise": 1_000_000, "oil_milli": 35_000, "cake_milli": 60_000, "cake_rate_paise": 3000, **kw}

    def stock(self, p):
        return Product.objects.get(pk=p.pk).stock_milli

    def test_everything_starts_off(self):
        self.assertEqual(self.call("get", "/api/oilmill/settings/").json(), {"allowed": True, "enabled": False, "loose_sale": False})
        self.assertEqual(self.call("post", "/api/oilmill/batches/", self.body()).status_code, 409)
        self.assertEqual(self.call("get", "/api/oilmill/batches/").json()["code"], "OFF")

    def test_loose_sale_is_its_own_switch_and_needs_the_mill_on(self):
        self.on()
        self.assertFalse(self.call("get", "/api/oilmill/settings/").json()["loose_sale"])
        with self.assertRaises(service.OilError) as c:
            service.require_loose_sale()
        self.assertEqual(c.exception.code, "LOOSE_OFF")
        self.on(loose_sale=True)
        service.require_loose_sale()
        self.call("patch", "/api/oilmill/settings/", {"enabled": False})   # mill off hides loose sale too
        self.assertFalse(self.call("get", "/api/oilmill/settings/").json()["loose_sale"])
        self.assertEqual(self.call("patch", "/api/oilmill/settings/", {"loose_sale": "yes"}).status_code, 400)

    def test_plan_lock(self):
        with override_settings(OILMILL_FEATURE_CHECK="dsp_oilmill.tests.test_oilmill.deny"):
            r = self.call("patch", "/api/oilmill/settings/", {"enabled": True})
            self.assertEqual((r.status_code, r.json()["code"]), (403, "FEATURE_LOCKED"))
            self.assertFalse(self.call("get", "/api/oilmill/settings/").json()["allowed"])

    def test_batch_moves_stock_and_sets_cost(self):
        self.on()
        r = self.call("post", "/api/oilmill/batches/", self.body())
        self.assertEqual(r.status_code, 201, r.content)
        b = r.json()["batch"]
        self.assertTrue(b["number"].startswith("GR-"))
        self.assertEqual((b["yield_bp"], b["oil_unit_paise"]), (3500, 23428))
        self.assertEqual((self.stock(self.seed), self.stock(self.oil), self.stock(self.cake)), (400_000, 35_000, 60_000))
        self.assertEqual(Product.objects.get(pk=self.oil.pk).cost_paise, 23428)
        n2 = self.call("post", "/api/oilmill/batches/", self.body(seed_milli=10_000, oil_milli=3_000, cake_milli=0)).json()["batch"]["number"]
        self.assertNotEqual(b["number"], n2)
        self.assertEqual(self.call("get", "/api/oilmill/batches/").json()["total"], 2)
        self.assertEqual(self.call("get", "/api/oilmill/batches/?q=ravi").json()["total"], 2)

    def test_not_enough_seed_changes_nothing(self):
        self.on()
        r = self.call("post", "/api/oilmill/batches/", self.body(seed_milli=900_000))
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(Batch.objects.count(), 0)
        self.assertEqual((self.stock(self.seed), self.stock(self.oil)), (500_000, 0))

    def test_bad_input(self):
        self.on()
        for kw in ({"seed_milli": 0}, {"oil_milli": -5}, {"seed_cost_paise": 1.5}, {"oil_product_id": str(self.seed.id)}, {"seed_product_id": "nope"},
                   {"cake_product_id": None}):
            self.assertEqual(self.call("post", "/api/oilmill/batches/", self.body(**kw)).status_code, 400, kw)
        self.assertEqual(Batch.objects.count(), 0)

    def test_cancel_puts_stock_back_once(self):
        self.on()
        b = self.call("post", "/api/oilmill/batches/", self.body()).json()["batch"]
        r = self.call("post", f"/api/oilmill/batches/{b['id']}/cancel/")
        self.assertEqual((r.status_code, r.json()["batch"]["state"]), (200, "cancelled"))
        self.assertEqual((self.stock(self.seed), self.stock(self.oil), self.stock(self.cake)), (500_000, 0, 0))
        self.assertEqual(self.call("post", f"/api/oilmill/batches/{b['id']}/cancel/").status_code, 409)
        self.assertEqual(Batch.objects.count(), 1)   # hidden, never deleted

    def test_cancel_refused_when_the_oil_is_already_sold(self):
        self.on()
        b = self.call("post", "/api/oilmill/batches/", self.body()).json()["batch"]
        catalog.adjust_stock(None, self.oil, "-30", "damage")
        r = self.call("post", f"/api/oilmill/batches/{b['id']}/cancel/")
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(Batch.objects.get(pk=b["id"]).state, "active")
        self.assertEqual(self.stock(self.seed), 400_000)


def deny(key):
    return key != "oilmill"
