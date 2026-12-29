import json

from django.test import SimpleTestCase, TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_catalog.django_app.models import Product
from dsp_masters.django_app.models import Tax
from dsp_oilmill.core import RuleError, pack_cost, suggested_price, whole
from dsp_oilmill.django_app.models import Fill, Material


class CoreCase(SimpleTestCase):
    def test_cost(self):
        # oil Rs.234.28 a litre, 500 ml pack, bottle Rs.12, charges 3+5+1+1
        c = pack_cost(23428, 500, 1200, 300, 500, 100, 100)
        self.assertEqual(c, {"oil_paise": 11714, "cost_paise": 13914})
        self.assertEqual(suggested_price(13914, 2000), 16696)
        self.assertEqual(suggested_price(13914, 0), 13914)

    def test_whole(self):
        for bad in (0, -1, 1.5, "3", True):
            with self.assertRaises(RuleError):
                whole(bad, "x")
        self.assertEqual(whole(0, "x", allow_zero=True), 0)


@override_settings(ROOT_URLCONF="dsp_oilmill.tests.urls", OILMILL_AUDIT_SINK="", OILMILL_FEATURE_CHECK="", CATALOG_AUDIT_SINK="")
class ApiCase(TestCase):
    def setUp(self):
        tax = Tax.objects.filter(rate_bp=0).first() or Tax.objects.first()

        def mk(name, unit, stock="0", cost=None):
            d = {"name": name, "price": "300", "tax_id": str(tax.id), "unit": unit, "stock": stock, "tax_inclusive": True}
            if cost:
                d["cost"] = cost
            return catalog.create_product(None, d)
        self.oil, self.pack = mk("Groundnut oil", "l", "100", "234.28"), mk("Groundnut oil 500 ml", "pcs")
        self.client.patch("/api/oilmill/settings/", data=json.dumps({"enabled": True}), content_type="application/json")

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def material(self, **kw):
        r = self.call("post", "/api/oilmill/materials/", {"name": "500 ml bottle", "kind": "bottle", "size_label": "500 ml", "alert_at": 20, **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["material"]

    def variant(self, mat=None, **kw):
        r = self.call("post", "/api/oilmill/variants/", {"label": "500 ml", "oil_product_id": str(self.oil.id), "pack_product_id": str(self.pack.id), "size_milli": 500,
                                                         "packing_paise": 300, "labour_paise": 500, "electricity_paise": 100, "other_paise": 100, "margin_bp": 2000,
                                                         **({"material_id": mat["id"]} if mat else {}), **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["variant"]

    def stock(self, p):
        return Product.objects.get(pk=p.pk).stock_milli

    def test_off_means_off(self):
        self.call("patch", "/api/oilmill/settings/", {"enabled": False})
        for m, p in (("post", "/api/oilmill/materials/"), ("get", "/api/oilmill/materials/"), ("post", "/api/oilmill/fills/"), ("get", "/api/oilmill/variants/")):
            self.assertEqual(self.call(m, p, {"name": "x"}).status_code, 409, p)

    def test_material_stock_ledger_and_alert(self):
        m = self.material()
        self.assertTrue(m["low"])          # 0 in stock <= alert 20
        r = self.call("post", f"/api/oilmill/materials/{m['id']}/receive/", {"qty": 100, "unit_cost_paise": 1200, "note": "Sri Packs bill 41"}).json()["material"]
        self.assertEqual((r["stock"], r["low"], r["unit_cost_paise"]), (100, False, 1200))
        r = self.call("post", f"/api/oilmill/materials/{m['id']}/adjust/", {"delta": -85, "note": "broken in transit"}).json()["material"]
        self.assertEqual((r["stock"], r["low"]), (15, True))
        self.assertEqual([x["id"] for x in self.call("get", "/api/oilmill/materials/alerts/").json()["items"]], [m["id"]])
        self.assertEqual(self.call("post", f"/api/oilmill/materials/{m['id']}/adjust/", {"delta": -16, "note": "x"}).status_code, 409)
        self.assertEqual(self.call("post", f"/api/oilmill/materials/{m['id']}/adjust/", {"delta": -1}).status_code, 400)   # a reason is needed
        self.assertEqual(self.call("post", f"/api/oilmill/materials/{m['id']}/receive/", {"qty": 0}).status_code, 400)
        mv = self.call("get", f"/api/oilmill/materials/{m['id']}/moves/").json()["items"]
        self.assertEqual([(x["reason"], x["delta"], x["after"]) for x in mv], [("adjusted", -85, 15), ("bought", 100, 100)])
        self.call("patch", f"/api/oilmill/materials/{m['id']}/", {"is_active": False})
        self.assertEqual(self.call("get", "/api/oilmill/materials/").json()["items"], [])
        self.assertEqual(Material.objects.count(), 1)       # hidden, not deleted

    def test_variant_shows_cost_and_suggested_price(self):
        m = self.material()
        self.call("post", f"/api/oilmill/materials/{m['id']}/receive/", {"qty": 50, "unit_cost_paise": 1200})
        v = self.variant(m)
        self.assertEqual((v["cost_paise"], v["suggested_paise"]), (13914, 16696))
        self.assertEqual(self.call("post", "/api/oilmill/variants/", {"label": "again", "oil_product_id": str(self.oil.id), "pack_product_id": str(self.pack.id), "size_milli": 500}).status_code, 409)
        self.assertEqual(self.call("post", "/api/oilmill/variants/", {"label": "x", "oil_product_id": str(self.oil.id), "pack_product_id": str(self.oil.id), "size_milli": 500}).status_code, 400)

    def test_fill_moves_all_three_stocks_and_cancel_undoes(self):
        m = self.material()
        self.call("post", f"/api/oilmill/materials/{m['id']}/receive/", {"qty": 50, "unit_cost_paise": 1200})
        v = self.variant(m)
        r = self.call("post", "/api/oilmill/fills/", {"variant_id": v["id"], "packs": 40})
        self.assertEqual(r.status_code, 201, r.content)
        f = r.json()["fill"]
        self.assertEqual((f["bulk_milli"], f["pack_cost_paise"]), (20_000, 13914))
        self.assertEqual((self.stock(self.oil), self.stock(self.pack), Material.objects.get().stock), (80_000, 40_000, 10))
        self.assertEqual(Product.objects.get(pk=self.pack.pk).cost_paise, 13914)
        self.assertEqual(self.call("get", "/api/oilmill/materials/alerts/").json()["items"][0]["stock"], 10)
        r2 = self.call("post", f"/api/oilmill/fills/{f['id']}/cancel/")
        self.assertEqual((r2.status_code, r2.json()["fill"]["state"]), (200, "cancelled"))
        self.assertEqual((self.stock(self.oil), self.stock(self.pack), Material.objects.get().stock), (100_000, 0, 50))
        self.assertEqual(self.call("post", f"/api/oilmill/fills/{f['id']}/cancel/").status_code, 409)
        self.assertEqual(Fill.objects.count(), 1)

    def test_fill_refused_when_short_and_changes_nothing(self):
        m = self.material()
        self.call("post", f"/api/oilmill/materials/{m['id']}/receive/", {"qty": 10})
        v = self.variant(m)
        self.assertEqual(self.call("post", "/api/oilmill/fills/", {"variant_id": v["id"], "packs": 11}).status_code, 409)      # not enough bottles
        self.assertEqual(self.call("post", "/api/oilmill/fills/", {"variant_id": v["id"], "packs": 300}).status_code, 409)     # not enough bulk oil (150 l)
        self.assertEqual((Fill.objects.count(), self.stock(self.oil), self.stock(self.pack), Material.objects.get().stock), (0, 100_000, 0, 10))
        for bad in (0, -2, 1.5, "3"):
            self.assertEqual(self.call("post", "/api/oilmill/fills/", {"variant_id": v["id"], "packs": bad}).status_code, 400)

    def test_cancel_fill_refused_when_packs_sold(self):
        v = self.variant()
        f = self.call("post", "/api/oilmill/fills/", {"variant_id": v["id"], "packs": 10}).json()["fill"]
        catalog.adjust_stock(None, self.pack, "-5", "damage")
        self.assertEqual(self.call("post", f"/api/oilmill/fills/{f['id']}/cancel/").status_code, 409)
        self.assertEqual((Fill.objects.get().state, self.stock(self.oil)), ("active", 95_000))

    def test_fill_uses_the_batch_cost_when_chosen(self):
        from dsp_oilmill.django_app import service
        seed = catalog.create_product(None, {"name": "Seed", "price": "100", "unit": "kg", "stock": "500", "tax_inclusive": True})
        b = service.create_batch(None, {"seed_product_id": str(seed.id), "oil_product_id": str(self.oil.id), "seed_milli": 100_000, "seed_cost_paise": 1_000_000, "oil_milli": 40_000})
        v = self.variant()
        f = self.call("post", "/api/oilmill/fills/", {"variant_id": v["id"], "packs": 2, "batch_id": str(b.id)}).json()["fill"]
        self.assertEqual((f["oil_unit_paise"], f["batch"]), (25000, b.number))
        other = catalog.create_product(None, {"name": "Til oil", "price": "100", "unit": "l", "tax_inclusive": True})
        v2 = self.call("post", "/api/oilmill/variants/", {"label": "t", "oil_product_id": str(other.id), "pack_product_id": str(catalog.create_product(None, {"name": "Til 1", "price": "1", "unit": "pcs", "tax_inclusive": True}).id), "size_milli": 1000}).json()["variant"]
        self.assertEqual(self.call("post", "/api/oilmill/fills/", {"variant_id": v2["id"], "packs": 1, "batch_id": str(b.id)}).status_code, 400)
