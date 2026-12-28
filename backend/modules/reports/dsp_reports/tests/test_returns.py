import json

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax
from dsp_returns.django_app import service as returns
from dsp_sales.django_app import service as sales


@override_settings(ROOT_URLCONF="dsp_reports.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class ReturnsInLedger(TestCase):
    def test_returns_reduce_net_sales_and_profit(self):
        tax = Tax.objects.get(rate_bp=500)
        p = catalog.create_product(None, {"name": "Sesame 500 ml", "price": "105", "tax_id": str(tax.id), "unit": "pcs", "stock": "10", "cost": "70"})
        inv = sales.create_invoice(None, {"lines": [{"product_id": str(p.id), "qty": "4"}], "pay": "cash"})
        inv = sales.get_invoice(inv.pk)
        line = inv.lines.first()
        returns.create_return(None, inv, {"reason": "unopened", "refund_method": "cash", "items": [{"line_id": line.id, "qty": "1"}]})
        d = self.client.get("/api/reports/ledger/").json()
        self.assertEqual(d["returns"]["count"], 1)
        self.assertEqual((d["totals"]["total_paise"], d["returns"]["total_paise"], d["totals"]["net_total_paise"]), (42000, 10500, 31500))
        # one unit back on the shelf: the profit it made (105 less GST 5 inclusive = 100.00 - 70.00 cost) goes away
        self.assertGreater(d["returns"]["profit_paise"], 0)
        self.assertEqual(d["totals"]["profit_paise"] - d["returns"]["profit_paise"], d["totals"]["net_profit_paise"] + d["expenses"]["total_paise"])
