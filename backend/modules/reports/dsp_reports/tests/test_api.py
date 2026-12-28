import json

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax


@override_settings(ROOT_URLCONF="dsp_reports.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class LedgerCase(TestCase):
    def product(self, **kw):
        tax = Tax.objects.get(rate_bp=500)
        return catalog.create_product(None, {"name": "Sesame 500 ml", "price": "105", "tax_id": str(tax.id), "unit": "pcs", "stock": "10", **kw})

    def sell(self, p, qty="1", pay="cash"):
        r = self.client.post("/api/sales/invoices/", data=json.dumps({"lines": [{"product_id": str(p.id), "qty": qty}], "pay": pay}), content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["invoice"]

    def get(self, query=""):
        return self.client.get("/api/reports/ledger/" + query)

    def test_by_day_totals_profit_and_cancelled(self):
        a = self.product(cost="70")
        self.sell(a, "2")
        self.sell(a, "1", "upi")
        gone = self.sell(a)
        self.client.post(f"/api/sales/cancel/{gone['id']}/", data=json.dumps({"reason": "wrong item"}), content_type="application/json")
        d = self.get().json()
        self.assertEqual(len(d["rows"]), 1)
        row = d["rows"][0]
        self.assertEqual((row["bills"], row["cancelled"], row["total_paise"], row["tax_paise"]), (2, 1, 31500, 1500))
        self.assertEqual(row["profit_paise"], 3 * (10000 - 7000))
        self.assertEqual(d["totals"]["total_paise"], 31500)
        self.assertEqual((d["by_pay"]["cash"], d["by_pay"]["upi"]), (21000, 10500))

    def test_sales_and_cost_make_the_profit(self):
        a = self.product(cost="70")
        self.sell(a, "2"); self.sell(a, "1")
        t = self.get().json()["totals"]
        self.assertEqual((t["sales_paise"], t["cost_paise"], t["profit_paise"]), (30000, 21000, 9000))   # before GST
        self.assertEqual(t["sales_paise"] - t["cost_paise"], t["profit_paise"])
        by_product = self.get("?group=product").json()["totals"]
        self.assertEqual((by_product["sales_paise"], by_product["cost_paise"]), (30000, 21000))

    def test_by_product_and_unknown_cost(self):
        a, b = self.product(cost="70"), self.product(name="Sesame 1 ltr", price="200")
        self.sell(a, "2")
        self.sell(b)
        d = self.get("?group=product").json()
        self.assertEqual([r["name"] for r in d["rows"]], ["Sesame 500 ml", "Sesame 1 ltr"])
        self.assertEqual((d["rows"][0]["qty_milli"], d["rows"][0]["profit_paise"], d["rows"][1]["unknown_lines"]), (2000, 6000, 1))
        self.assertEqual((d["totals"]["bills"], d["totals"]["unknown_lines"]), (2, 1))

    def test_period_filter_and_csv(self):
        a = self.product(name="=SUM(A1)", cost="70")
        self.sell(a)
        empty = self.get("?from=2020-01-01&to=2020-01-31").json()
        self.assertEqual(empty["rows"], [])
        self.assertEqual((empty["totals"]["total_paise"], empty["totals"]["profit_paise"], empty["totals"]["bills"]), (0, 0, 0))
        r = self.client.get("/api/reports/ledger.csv?group=product")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        text = r.content.decode("utf-8-sig")
        self.assertIn("'=SUM(A1)", text)
        self.assertIn("105.00", text)

    def test_locked_plan(self):
        with override_settings(REPORTS_FEATURE_CHECK="dsp_reports.tests.test_api.nothing"):
            r = self.get()
        self.assertEqual((r.status_code, r.json()["code"]), (403, "FEATURE_LOCKED"))


def nothing(key):
    return False


@override_settings(ROOT_URLCONF="dsp_reports.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class ExpenseLedgerTests(LedgerCase):
    def month(self):
        from django.utils import timezone
        return timezone.localdate().strftime("%Y-%m"), timezone.localdate()

    def save_sheet(self, sheet):
        from dsp_expenses.django_app.service import save_sheet
        save_sheet(None, self.month()[0], sheet)

    def test_expenses_come_off_the_profit(self):
        import calendar
        from fractions import Fraction
        a = self.product(cost="70")
        self.sell(a, "2")                                     # profit 2 x 30 = 6000
        cat = catalog.create_category(None, "Edible Oil")
        sheet = {"rent": 3_000_000, "labor": 600_000, "custom": [{"name": "Washroom", "amount_paise": 150_000}]}
        a.category_id = cat.id; a.save()
        sheet["unit_rates"] = [{"category_id": str(cat.id), "name": "Edible Oil", "rate_paise": 1000}]
        self.save_sheet(sheet)
        _, today = self.month()
        d = self.get(f"?from={today.isoformat()}&to={today.isoformat()}").json()
        dim = calendar.monthrange(today.year, today.month)[1]
        one_day = lambda x: int(Fraction(x, dim) + Fraction(1, 2))
        labels = {i["label"]: i["amount_paise"] for i in d["expenses"]["items"]}
        self.assertEqual(labels["Shop rent"], one_day(3_000_000))
        self.assertEqual(labels["Washroom"], one_day(150_000))
        self.assertEqual(labels["Electricity: Edible Oil"], 2000)           # 10 rupees x 2 sold
        self.assertEqual(d["expenses"]["purchase_paise"], 14000)             # 2 x 70 rupees
        self.assertEqual(d["totals"]["net_profit_paise"], d["totals"]["profit_paise"] - d["expenses"]["total_paise"])
        self.assertEqual(d["totals"]["profit_paise"], 6000)

    def test_monthly_amounts_are_spread_over_the_days(self):
        from datetime import date
        from dsp_expenses.django_app.service import save_sheet
        from dsp_reports.django_app.costs import period_costs
        from dsp_sales.django_app.models import Invoice
        save_sheet(None, "2026-02", {"rent": 2_800_000})
        self.assertEqual(period_costs(date(2026, 2, 1), date(2026, 2, 7), Invoice.objects.none())["total_paise"], 700_000)       # 7 of 28 days
        save_sheet(None, "2026-01", {"rent": 3_100_000})
        # 30 and 31 Jan at 1/31 each, then 1 and 2 Feb at 1/28 each (January's rent carries on until February has its own sheet)
        self.assertEqual(period_costs(date(2026, 1, 30), date(2026, 2, 2), Invoice.objects.none())["total_paise"], 200_000 + 200_000)
        self.assertEqual(period_costs(date(2026, 1, 1), date(2026, 1, 31), Invoice.objects.none())["total_paise"], 3_100_000)

    def test_locked_expenses_leave_gross_profit_only(self):
        self.sell(self.product(cost="70"))
        with override_settings(REPORTS_FEATURE_CHECK="dsp_reports.tests.test_api.all_but_expenses"):
            d = self.get().json()
        self.assertNotIn("expenses", d)
        self.assertNotIn("net_profit_paise", d["totals"])


def all_but_expenses(key):
    return key != "expenses"


class TargetProgressTests(ExpenseLedgerTests):
    def test_targets_are_paid_in_order_by_the_profit(self):
        import calendar
        a = self.product(cost="70")
        self.sell(a, "2")                                                                    # profit 6000 = 60 rupees
        _, today = self.month()
        dim = calendar.monthrange(today.year, today.month)[1]
        self.save_sheet({"rent": 2_000 * dim, "targets": [{"source": "rent"}, {"source": "own", "name": "Shop loan", "amount_paise": 4_000 * dim}]})
        d = self.get(f"?from={today.isoformat()}&to={today.isoformat()}").json()
        rent, loan = d["targets"]["items"]
        self.assertEqual((rent["name"], rent["amount_paise"], rent["covered"]), ("Shop rent", 2000, True))     # 20 rupees a day, covered
        self.assertEqual((loan["amount_paise"], loan["achieved_paise"], loan["short_paise"], loan["covered"]), (4000, 4000, 0, True))   # 40 more, covered
        self.assertEqual((d["targets"]["total_paise"], d["targets"]["left_paise"]), (6000, 0))
        self.save_sheet({"rent": 2_000 * dim, "targets": [{"source": "rent"}, {"source": "own", "name": "Shop loan", "amount_paise": 10_000 * dim}]})
        d = self.get(f"?from={today.isoformat()}&to={today.isoformat()}").json()
        rent, loan = d["targets"]["items"]
        self.assertEqual((rent["covered"], loan["achieved_paise"], loan["short_paise"], loan["covered"]), (True, 4000, 6000, False))      # 100 a day: 40 of it reached

    def test_no_targets_set(self):
        self.sell(self.product(cost="70"))
        self.assertEqual(self.get().json()["targets"], {"items": [], "total_paise": 0, "achieved_paise": 0, "left_paise": 3000})   # nothing to cover; the profit is all left


    def test_by_cashier_splits_payments_and_counts_cancelled(self):
        a = self.product(cost="70")
        self.sell(a, "2"); self.sell(a, "1", "upi")
        gone = self.sell(a)
        self.client.post(f"/api/sales/cancel/{gone['id']}/", data=json.dumps({"reason": "wrong item"}), content_type="application/json")
        d = self.get("?group=cashier").json()
        self.assertEqual(len(d["rows"]), 1)
        r = d["rows"][0]
        self.assertEqual((r["bills"], r["cancelled"], r["total_paise"], r["cash_paise"], r["upi_paise"], r["credit_paise"]), (2, 1, 31500, 21000, 10500, 0))
        self.assertEqual(r["profit_paise"], 3 * 3000)
        self.assertEqual((d["totals"]["bills"], d["totals"]["cancelled"], d["totals"]["total_paise"]), (2, 1, 31500))
        csv = self.client.get("/api/reports/ledger.csv?group=cashier").content.decode()
        self.assertIn("Cashier,Bills,Cancelled", csv)

    def test_by_counter_and_by_payment(self):
        a = self.product(cost="70")
        self.sell(a, "2")                                   # no counter on this one (owner's PC)
        with self.settings(SALES_COUNTER="dsp_reports.tests.urls.counter_one"):
            self.sell(a, "1", "upi")
        d = self.get("?group=counter").json()
        names = {r["name"]: r for r in d["rows"]}
        self.assertEqual(set(names), {"Counter 1", "No counter (owner's PC or older bills)"})
        self.assertEqual((names["Counter 1"]["bills"], names["Counter 1"]["upi_paise"], names["Counter 1"]["total_paise"]), (1, 10500, 10500))
        self.assertEqual(names["No counter (owner's PC or older bills)"]["cash_paise"], 21000)
        self.assertEqual(d["totals"]["total_paise"], 31500)
        p = self.get("?group=payment").json()
        self.assertEqual([(r["name"], r["bills"], r["total_paise"], r["share_bp"]) for r in p["rows"]], [("Cash", 1, 21000, 6667), ("UPI", 1, 10500, 3333)])
        self.assertIn("Payment,Bills,Sold", self.client.get("/api/reports/ledger.csv?group=payment").content.decode())
        self.assertIn("Counter,Bills,Cancelled", self.client.get("/api/reports/ledger.csv?group=counter").content.decode())
