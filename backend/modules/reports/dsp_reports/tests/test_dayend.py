import json

from django.test import TestCase, override_settings

from dsp_accounts.django_app import service as accounts
from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax
from dsp_shifts.django_app import service as shifts


@override_settings(ROOT_URLCONF="dsp_reports.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record", SHIFTS_AUDIT_SINK="dsp_audit.django_app.sink.record")
class DayEndTests(TestCase):
    def test_day_end_sheet_joins_sales_and_shifts(self):
        from dsp_sales.django_app import service as sales
        owner = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        tax = Tax.objects.get(rate_bp=500)
        p = catalog.create_product(None, {"name": "Sesame 500 ml", "price": "100", "tax_id": str(tax.id), "unit": "pcs", "stock": "50", "cost": "60"})
        shifts.start(owner, {"opening_paise": 100_00})
        sales.create_invoice(owner, {"lines": [{"product_id": str(p.id), "qty": "3"}], "pay": "cash"})
        sales.create_invoice(owner, {"lines": [{"product_id": str(p.id), "qty": "1"}], "pay": "upi"})
        shifts.close(owner, {"counted_paise": 395_00, "note": "five rupees short"})      # should be 100 + 300 = 400
        d = self.client.get("/api/reports/day-end/").json()
        self.assertEqual((d["bills"], d["sales_paise"], d["by_pay"]["cash"], d["by_pay"]["upi"]), (2, 400_00, 300_00, 100_00))
        sh = d["shifts"]
        self.assertEqual((len(sh["rows"]), sh["open"], sh["expected_paise"], sh["counted_paise"], sh["short_paise"], sh["extra_paise"]), (1, 0, 400_00, 395_00, 5_00, 0))
        self.assertIn("profit_paise", d)
        csv = self.client.get("/api/reports/day-end.csv").content.decode("utf-8-sig")
        self.assertIn("Paid by cash,300.00", csv)
        self.assertIn("owner@shop.test", csv)

    def test_bad_date_falls_back_to_today(self):
        self.assertEqual(self.client.get("/api/reports/day-end/?date=nonsense").status_code, 200)
