import calendar
import json
from datetime import date

from django.test import TestCase, override_settings
from django.utils import timezone

from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax
from dsp_purchases.django_app.models import Purchase, PurchaseLine


@override_settings(ROOT_URLCONF="dsp_reports.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class InventoryReports(TestCase):
    def product(self, **kw):
        tax = Tax.objects.get(rate_bp=500)
        return catalog.create_product(None, {"name": "Sesame 500 ml", "price": "105", "tax_id": str(tax.id), "unit": "pcs", "stock": "10", **kw})

    def get(self, path):
        return self.client.get("/api/reports/" + path)

    def buy(self, p, qty_milli, cost, supplier="Ravi Traders", day=None, paid=0, status="active", number="PUR-1"):
        total = cost * qty_milli // 1000
        pur = Purchase.objects.create(number=number, supplier_name=supplier, date=day or timezone.localdate(), total_paise=total, paid_paise=paid, status=status)
        PurchaseLine.objects.create(purchase=pur, product_id=p.id, name=p.name, unit="pcs", qty_milli=qty_milli, cost_paise=cost, total_paise=total)

    def test_stock_value_and_low_items(self):
        a = self.product(cost="70", stock="10", reorder="1")                        # 10 x 70 = 700 rupees
        b = self.product(name="Groundnut 1 ltr", price="200", cost="100", stock="2", reorder="5")   # low
        self.product(name="No cost", price="50", stock="3", reorder="1")
        d = self.get("stock/").json()
        self.assertEqual((d["totals"]["value_paise"], d["totals"]["low"], d["totals"]["no_cost"]), (70000 + 20000, 1, 1))
        self.assertEqual(d["rows"][0]["name"], a.name)                  # most valuable first
        self.assertEqual([r["name"] for r in self.get("stock/?low=1").json()["rows"]], [b.name])
        csv = self.get("stock.csv").content.decode()
        self.assertIn("Stock value", csv)
        self.assertEqual(self.get("stock/").status_code, 200)

    def test_purchases_by_day_supplier_item_skip_cancelled(self):
        a = self.product()
        self.buy(a, 10000, 7000, paid=20000, number="PUR-1")
        self.buy(a, 5000, 8000, supplier="Other Co", number="PUR-2")
        self.buy(a, 1000, 9000, status="cancelled", number="PUR-3")
        day = self.get("purchases/").json()
        self.assertEqual((day["totals"]["count"], day["totals"]["total_paise"], day["totals"]["paid_paise"], day["totals"]["due_paise"]), (2, 110000, 20000, 90000))
        self.assertEqual(len(day["rows"]), 1)
        sup = self.get("purchases/?group=supplier").json()["rows"]
        self.assertEqual([(r["name"], r["total_paise"]) for r in sup], [("Ravi Traders", 70000), ("Other Co", 40000)])
        item = self.get("purchases/?group=item").json()["rows"][0]
        self.assertEqual((item["qty_milli"], item["total_paise"], item["avg_cost_paise"]), (15000, 110000, 7333))
        self.assertIn("Still owed", self.get("purchases.csv").content.decode())
        self.assertIn("Average price per unit", self.get("purchases.csv?group=item").content.decode())

    def test_expenses_per_day_add_up_to_the_month(self):
        from dsp_expenses.django_app.service import save_sheet
        today = timezone.localdate()
        first, dim = today.replace(day=1), calendar.monthrange(today.year, today.month)[1]
        cat = catalog.create_category(None, "Edible Oil")
        a = self.product(cost="70")
        a.category_id = cat.id; a.save()
        save_sheet(None, today.strftime("%Y-%m"), {"rent": 100_001, "custom": [{"name": "Washroom", "amount_paise": 31_000}],
                                                     "unit_rates": [{"category_id": str(cat.id), "name": "Edible Oil", "rate_paise": 1000}]})
        self.client.post("/api/sales/invoices/", data=json.dumps({"lines": [{"product_id": str(a.id), "qty": "2"}], "pay": "cash"}), content_type="application/json")
        last = first.replace(day=dim)
        d = self.get(f"expenses/?from={first.isoformat()}&to={last.isoformat()}").json()
        self.assertEqual(len(d["rows"]), dim)
        self.assertEqual(d["rows"][0]["date"], last.isoformat())             # newest first
        self.assertEqual(d["totals"]["fixed_paise"], 100_001 + 31_000)      # the month adds up exactly, no paise lost
        self.assertEqual(d["totals"]["unit_paise"], 2000)
        row = next(r for r in d["rows"] if r["date"] == today.isoformat())
        self.assertEqual((row["unit_paise"], row["sales_paise"]), (2000, 21000))
        self.assertEqual({i["label"] for i in d["totals"]["items"]}, {"Shop rent", "Washroom", "Electricity: Edible Oil"})
        self.assertIn("Total expenses", self.get(f"expenses.csv?from={first.isoformat()}&to={last.isoformat()}").content.decode())

    def test_plan_lock(self):
        with self.settings(REPORTS_FEATURE_CHECK="dsp_reports.tests.urls.deny"):
            for p in ("stock/", "purchases/", "expenses/", "stock.csv"):
                self.assertEqual(self.get(p).status_code, 403, p)
