import json

from django.test import SimpleTestCase, TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_catalog.django_app.models import Product
from dsp_masters.django_app.models import Tax
from dsp_oilmill.core import job_charge
from dsp_oilmill.django_app.models import JobWork


class CoreCase(SimpleTestCase):
    def test_charge(self):
        self.assertEqual(job_charge(50_000, 800), 40_000)          # 50 kg at Rs.8 = Rs.400
        self.assertEqual(job_charge(12_345, 800), 9876)            # rounded down to the paisa
        self.assertEqual(job_charge(0, 800), 0)


@override_settings(ROOT_URLCONF="dsp_oilmill.tests.urls", OILMILL_AUDIT_SINK="", OILMILL_FEATURE_CHECK="", CATALOG_AUDIT_SINK="")
class ApiCase(TestCase):
    def setUp(self):
        tax = Tax.objects.filter(rate_bp=0).first() or Tax.objects.first()
        mk = lambda n, u, **kw: catalog.create_product(None, {"name": n, "price": "8", "tax_id": str(tax.id), "unit": u, "tax_inclusive": True, **kw})  # noqa: E731
        self.seed, self.svc = mk("Groundnut seed", "kg", stock="100"), mk("Oil expelling: Groundnut", "kg", track_stock=False)
        self.client.patch("/api/oilmill/settings/", data=json.dumps({"enabled": True}), content_type="application/json")

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def rate(self, rupees=800):
        r = self.call("post", "/api/oilmill/rates/", {"seed_product_id": str(self.seed.id), "rate_paise": rupees, "service_product_id": str(self.svc.id)})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["rate"]

    def job(self, **kw):
        r = self.call("post", "/api/oilmill/jobs/", {"customer_name": "Murugan", "customer_phone": "9876543210", "seed_product_id": str(self.seed.id), "seed_milli": 50_000, **kw})
        return r

    def test_job_needs_a_rate(self):
        r = self.job()
        self.assertEqual((r.status_code, r.json()["code"]), (409, "NO_RATE"))

    def test_rates(self):
        r = self.rate()
        self.assertEqual(self.call("post", "/api/oilmill/rates/", {"seed_product_id": str(self.seed.id), "rate_paise": 900}).status_code, 409)   # one rate per seed
        self.assertEqual(self.call("post", "/api/oilmill/rates/", {"seed_product_id": str(self.seed.id), "rate_paise": -1}).status_code, 400)
        self.assertEqual(self.call("patch", f"/api/oilmill/rates/{r['id']}/", {"rate_paise": 1000}).json()["rate"]["rate_paise"], 1000)
        self.call("patch", f"/api/oilmill/rates/{r['id']}/", {"is_active": False})
        self.assertFalse(self.call("get", "/api/oilmill/rates/").json()["items"][0]["is_active"])   # hidden, still listed for the owner

    def test_full_flow_and_no_stock_moves(self):
        self.rate()
        j = self.job().json()["job"]
        self.assertEqual((j["state"], j["charge_paise"], j["rate_paise"], j["service_product_id"]), ("received", 40_000, 800, str(self.svc.id)))
        self.assertEqual(self.call("post", f"/api/oilmill/jobs/{j['id']}/deliver/", {}).status_code, 409)     # not pressed yet
        p = self.call("post", f"/api/oilmill/jobs/{j['id']}/press/", {"oil_milli": 17_000, "cake_milli": 30_000}).json()["job"]
        self.assertEqual((p["state"], p["yield_bp"]), ("pressed", 3400))
        self.assertEqual(self.call("post", f"/api/oilmill/jobs/{j['id']}/press/", {"oil_milli": 1}).status_code, 409)
        d = self.call("post", f"/api/oilmill/jobs/{j['id']}/deliver/", {"bill_ref": "INV-12"}).json()["job"]
        self.assertEqual((d["state"], d["bill_ref"]), ("delivered", "INV-12"))
        self.assertEqual(self.call("post", f"/api/oilmill/jobs/{j['id']}/cancel/").status_code, 409)
        self.assertEqual(Product.objects.get(pk=self.seed.pk).stock_milli, 100_000)       # the customer's seed never touched the shop's stock

    def test_rate_change_does_not_change_an_old_job(self):
        r = self.rate()
        j = self.job().json()["job"]
        self.call("patch", f"/api/oilmill/rates/{r['id']}/", {"rate_paise": 2000})
        self.assertEqual(self.call("get", "/api/oilmill/jobs/").json()["items"][0]["charge_paise"], 40_000)
        self.assertEqual(self.job().json()["job"]["charge_paise"], 100_000)
        self.assertNotEqual(j["id"], "")

    def test_cancel_search_and_bad_input(self):
        self.rate()
        a, b = self.job().json()["job"], self.job(customer_name="Selvi", customer_phone="9000000000").json()["job"]
        self.assertNotEqual(a["number"], b["number"])
        self.assertEqual(self.call("post", f"/api/oilmill/jobs/{a['id']}/cancel/").json()["job"]["state"], "cancelled")
        self.assertEqual(self.call("get", "/api/oilmill/jobs/?state=open").json()["total"], 1)
        self.assertEqual(self.call("get", "/api/oilmill/jobs/?q=9876").json()["total"], 1)
        self.assertEqual(self.call("get", "/api/oilmill/jobs/").json()["total"], 2)          # cancelled stays listed
        for kw in ({"customer_name": ""}, {"seed_milli": 0}, {"seed_milli": 1.5}, {"seed_product_id": "x"}):
            self.assertEqual(self.job(**kw).status_code, 400, kw)
        self.assertEqual(JobWork.objects.count(), 2)
        self.call("patch", "/api/oilmill/settings/", {"enabled": False})
        self.assertEqual(self.job().status_code, 409)
