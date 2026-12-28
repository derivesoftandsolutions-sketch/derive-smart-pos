from datetime import date

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax
from dsp_purchases.django_app.models import Purchase, PurchaseLine


@override_settings(ROOT_URLCONF="dsp_reports.tests.urls")
class ReorderTests(TestCase):
    def test_low_items_grouped_by_last_supplier_with_suggested_quantity(self):
        tax = Tax.objects.get(rate_bp=500)
        mk = lambda name, stock, **kw: catalog.create_product(None, {"name": name, "price": "100", "tax_id": str(tax.id), "unit": "pcs", "stock": stock, "cost": "60", **kw})
        oil = mk("Mustard oil 1 l", "3", reorder="10")           # low: refill to 20 -> buy 17
        rice = mk("Rice 1 kg", "50", reorder="10")               # fine
        soap = mk("Soap", "0", reorder="4")                      # low, never bought from anyone
        from dsp_purchases.django_app.models import Supplier
        sup = Supplier.objects.create(name="Shree Traders")
        pur = Purchase.objects.create(number="PUR-0001", supplier=sup, supplier_name="Shree Traders", date=date.today(), total_paise=1000)
        PurchaseLine.objects.create(purchase=pur, product_id=oil.id, name=oil.name, unit="pcs", qty_milli=10_000, cost_paise=70_00, total_paise=700_00)
        d = self.client.get("/api/reports/reorder/").json()
        names = {g["supplier"]: [r["name"] for r in g["rows"]] for g in d["groups"]}
        self.assertEqual(names, {"Shree Traders": ["Mustard oil 1 l"], "No supplier yet": ["Soap"]})
        row = d["groups"][0]["rows"][0]
        self.assertEqual((row["suggest_milli"], row["cost_paise"], row["estimate_paise"]), (17_000, 70_00, 17 * 70_00))
        self.assertEqual((d["groups"][0]["supplier_id"], row["product_id"]), (str(sup.id), str(oil.id)))
        self.assertEqual(d["groups"][1]["supplier_id"], "")
        self.assertEqual(d["totals"]["items"], 2)
        self.assertNotIn(rice.name, sum(names.values(), []))
        csv = self.client.get("/api/reports/reorder.csv").content.decode("utf-8-sig")
        self.assertIn("Shree Traders,Mustard oil 1 l,pcs,3,0,17", csv)
