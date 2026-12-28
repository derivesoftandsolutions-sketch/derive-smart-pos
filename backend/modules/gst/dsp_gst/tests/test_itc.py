import unittest

from dsp_gst.core import build, itc, three_b
from dsp_purchases.core import cost_before_gst, line_tax

from .test_api import FROM, GstCase, KA_GSTIN, SHOP_GSTIN

SHOP = "33"


def buy(number, gstin, pos, lines):
    return {"number": number, "bill_no": "B" + number, "date": "2026-12-01", "name": "Supplier", "gstin": gstin, "pos": pos, "total_paise": sum(t + x for _, t, x in lines),
            "lines": [{"name": "x", "hsn": "1001", "rate_bp": r, "taxable_paise": t, "tax_paise": x} for r, t, x in lines]}


class MathTests(unittest.TestCase):
    def test_line_tax(self):
        self.assertEqual(line_tax(10500, 500, True), (500, 10500))          # typed cost holds the GST
        self.assertEqual(line_tax(10000, 500, False), (500, 10500))         # GST on top
        self.assertEqual(line_tax(10000, 0, False), (0, 10000))
        self.assertEqual(line_tax(1, 1800, False), (0, 1))

    def test_cost_before_gst(self):
        self.assertEqual(cost_before_gst(10500, 500, True), 10000)
        self.assertEqual(cost_before_gst(10000, 500, False), 10000)
        self.assertEqual(cost_before_gst(10500, 0, True), 10500)


class ItcCoreTests(unittest.TestCase):
    def test_split_by_supplier_state_and_blocked(self):
        got = itc([buy("P1", "33AAAAA0000A1Z9", "33", [(500, 10000, 500)]), buy("P2", KA_GSTIN, "29", [(1800, 20000, 3600), (0, 5000, 0)]), buy("P3", "", "", [(500, 10000, 500)])], SHOP)
        self.assertEqual([(r["number"], r["cgst_paise"], r["sgst_paise"], r["igst_paise"]) for r in got["rows"]], [("P1", 250, 250, 0), ("P2", 0, 0, 3600)])
        self.assertEqual((got["tax_paise"], got["blocked_tax_paise"], got["blocked"]), (4100, 500, ["P3"]))
        self.assertEqual(got["total"]["taxable_paise"], 30000)

    def test_net_payable(self):
        rep = build([{"number": "A1", "date": "d", "total_paise": 11800, "gstin": "", "pos": "33", "name": "", "lines": [{"name": "r", "hsn": "1", "unit": "kg", "qty_milli": 1000, "rate_bp": 1800, "taxable_paise": 10000, "tax_paise": 1800}]}], [], SHOP)
        rep["itc"] = itc([buy("P1", KA_GSTIN, "29", [(1800, 5000, 900)])], SHOP)
        b = three_b(rep, SHOP)
        self.assertEqual((b["tax_payable_paise"], b["itc_paise"], b["net_payable_paise"]), (1800, 900, 900))
        self.assertEqual(b["itc"]["igst_paise"], 900)


class ItcApiTests(GstCase):
    def supplier(self, name, phone, gstin=""):
        from dsp_purchases.django_app import service as purchases
        return purchases.create_supplier(None, {"name": name, "phone": phone, "gstin": gstin})

    def purchase(self, supplier, rate, cost="100", qty="10", incl=True, kind="purchase", **extra):
        from dsp_purchases.django_app import service as purchases
        data = {"lines": [{"product_id": str(self.rice.id), "qty": qty, "cost": cost, "tax_bp": rate, "hsn": "1001"}], "date": FROM, "supplier_id": str(supplier.id) if supplier else None,
                "paid": "0" if not supplier else "0", "cost_includes_gst": incl, "bill_no": "SB-7", **extra}
        if supplier is None:
            data["paid"] = str(int(float(cost) * float(qty)))
            data["method"] = "cash"
        return purchases.create_purchase(None, data, kind=kind)

    def test_purchase_records_gst_and_ex_gst_cost(self):
        ka = self.supplier("KA Seeds", "9111111111", KA_GSTIN)
        p = self.purchase(ka, 500, cost="105", qty="10", incl=True)                     # Rs.1050 incl 5%: GST 50
        self.assertEqual((p.total_paise, p.supplier_gstin, p.supply_state), (105000, KA_GSTIN, "29"))
        l = p.lines.first()
        self.assertEqual((l.tax_paise, l.tax_bp, l.hsn), (5000, 500, "1001"))
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.cost_paise, 10000)                                    # profit is before GST: cost without the claimable GST
        p2 = self.purchase(ka, 500, cost="100", qty="10", incl=False)                    # Rs.1000 + 5% = 1050
        self.assertEqual((p2.total_paise, p2.lines.first().tax_paise), (105000, 5000))

    def test_report_itc(self):
        tn = self.supplier("TN Mills", "9111111112", SHOP_GSTIN)
        ka = self.supplier("KA Seeds", "9111111111", KA_GSTIN)
        self.purchase(tn, 500, cost="105", qty="10")                  # GST 50 -> CGST 25 + SGST 25
        self.purchase(ka, 1800, cost="100", qty="10", incl=False)     # GST 180 -> IGST
        self.purchase(None, 500, cost="105", qty="10")                # cash purchase, no supplier: not claimable
        gone = self.purchase(ka, 500, cost="105", qty="10")
        from dsp_purchases.django_app import service as purchases
        purchases.cancel_purchase(None, gone, "entered twice")
        self.bill(self.tool, "1")                                     # sale: Rs.1000 + 18% = 180 output tax
        rep = self.report()
        it = rep["itc"]
        self.assertEqual((it["total"]["cgst_paise"], it["total"]["sgst_paise"], it["total"]["igst_paise"]), (2500, 2500, 18000))
        self.assertEqual((it["tax_paise"], it["blocked_tax_paise"], len(it["rows"])), (23000, 5000, 2))
        b = rep["gstr3b"]
        self.assertEqual((b["tax_payable_paise"], b["itc_paise"], b["net_payable_paise"]), (18000, 23000, -5000))     # more credit than tax: carried forward

    def test_production_is_not_claimable_and_csv(self):
        ka = self.supplier("KA Seeds", "9111111111", KA_GSTIN)
        self.purchase(None, 500, cost="50", qty="10", kind="production")
        self.assertEqual(self.report()["itc"]["tax_paise"], 0)
        self.purchase(ka, 500, cost="105", qty="10")
        from datetime import date, timedelta
        to = (date.today() + timedelta(days=2)).isoformat()
        body = self.client.get(f"/api/gst/export/?table=itc&from={FROM}&to={to}").content.decode()
        self.assertIn(KA_GSTIN, body)
        self.assertIn("SB-7", body)
        self.assertIn("1000.00", body)

    def test_bad_tax_input(self):
        from dsp_purchases.django_app import service as purchases
        ka = self.supplier("KA Seeds", "9111111111", KA_GSTIN)
        for extra in ({"tax_bp": 99999}, {"tax_bp": True}, {"hsn": "12"}):
            line = {"product_id": str(self.rice.id), "qty": "1", "cost": "10", **extra}
            with self.assertRaises(purchases.PurchasesError):
                purchases.create_purchase(None, {"lines": [line], "date": FROM, "supplier_id": str(ka.id)})


if __name__ == "__main__":
    unittest.main()
