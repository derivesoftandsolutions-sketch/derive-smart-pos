import unittest

from dsp_gst.core import build, checks, split_tax, table_of, three_b, uqc

SHOP = "33"


def line(rate, taxable, tax, hsn="1001", unit="kg", qty=1000, name="Rice"):
    return {"name": name, "hsn": hsn, "unit": unit, "qty_milli": qty, "rate_bp": rate, "taxable_paise": taxable, "tax_paise": tax}


def inv(number, lines, gstin="", pos="33", total=None):
    return {"number": number, "date": "2026-12-01", "total_paise": total if total is not None else sum(l["taxable_paise"] + l["tax_paise"] for l in lines),
            "gstin": gstin, "pos": pos, "name": "Buyer", "lines": lines}


class SplitTests(unittest.TestCase):
    def test_same_state_halves_with_odd_paisa_to_sgst(self):
        self.assertEqual(split_tax(101, True), (50, 51, 0))
        self.assertEqual(split_tax(100, True), (50, 50, 0))

    def test_other_state_is_all_igst(self):
        self.assertEqual(split_tax(101, False), (0, 0, 101))

    def test_units(self):
        self.assertEqual((uqc("kg"), uqc("PCS"), uqc("weird")), ("KGS", "PCS", "OTH"))


class TableTests(unittest.TestCase):
    def test_tables(self):
        self.assertEqual(table_of({"gstin": "x", "pos": "29", "total_paise": 1}, SHOP), "b2b")
        self.assertEqual(table_of({"gstin": "", "pos": "29", "total_paise": 100_000_01}, SHOP), "b2cl")
        self.assertEqual(table_of({"gstin": "", "pos": "29", "total_paise": 100_000_00}, SHOP), "b2cs")      # exactly the limit is still small
        self.assertEqual(table_of({"gstin": "", "pos": "33", "total_paise": 500_000_00}, SHOP), "b2cs")      # same state is never large
        self.assertEqual(table_of({"gstin": "", "pos": "", "total_paise": 500_000_00}, SHOP), "b2cs")


class BuildTests(unittest.TestCase):
    def test_b2c_same_state_is_cgst_sgst_by_rate(self):
        rep = build([inv("A1", [line(500, 10000, 500)]), inv("A2", [line(500, 20000, 1000), line(1800, 10000, 1800, hsn="3004")])], [], SHOP)
        rows = {r["rate_bp"]: r for r in rep["b2cs"]}
        self.assertEqual((rows[500]["taxable_paise"], rows[500]["cgst_paise"], rows[500]["sgst_paise"], rows[500]["igst_paise"]), (30000, 750, 750, 0))
        self.assertEqual((rows[1800]["cgst_paise"], rows[1800]["sgst_paise"]), (900, 900))
        self.assertEqual(rep["b2b"], [])
        self.assertEqual(rep["net"]["taxable_paise"], 40000)

    def test_b2b_is_one_row_per_bill_and_rate(self):
        rep = build([inv("A1", [line(500, 10000, 500), line(500, 10000, 500), line(1800, 1000, 180)], gstin="29BBBBB1111B1ZJ", pos="29")], [], SHOP)
        self.assertEqual([(r["rate_bp"], r["taxable_paise"], r["igst_paise"], r["cgst_paise"]) for r in rep["b2b"]], [(500, 20000, 1000, 0), (1800, 1000, 180, 0)])
        self.assertEqual(rep["b2b"][0]["value_paise"], 21000 + 1180)
        self.assertEqual(rep["counts"]["b2b"], 1)

    def test_large_inter_state_to_unregistered_goes_to_b2cl(self):
        big = inv("A1", [line(1800, 100_000_00, 18_000_00)], pos="29")
        rep = build([big, inv("A2", [line(1800, 10000, 1800)], pos="29")], [], SHOP)
        self.assertEqual([r["number"] for r in rep["b2cl"]], ["A1"])
        self.assertEqual([(r["pos"], r["taxable_paise"], r["igst_paise"]) for r in rep["b2cs"]], [("29", 10000, 1800)])

    def test_credit_notes(self):
        sale = inv("A1", [line(500, 10000, 500, qty=2000)], gstin="29BBBBB1111B1ZJ", pos="29")
        note = {"number": "CN1", "date": "2026-12-02", "total_paise": 5250, "invoice_number": "A1", "invoice_date": "2026-12-01", "gstin": "29BBBBB1111B1ZJ", "name": "B", "pos": "29",
                "orig_total_paise": 10500, "lines": [line(500, 5000, 250, qty=1000)]}
        small = {"number": "CN2", "date": "2026-12-02", "total_paise": 1050, "invoice_number": "A2", "invoice_date": "2026-12-01", "gstin": "", "name": "", "pos": "33",
                 "orig_total_paise": 1050, "lines": [line(500, 1000, 50, qty=1000)]}
        rep = build([sale, inv("A2", [line(500, 1000, 50)])], [note, small], SHOP)
        self.assertEqual([(r["number"], r["invoice_number"], r["igst_paise"]) for r in rep["cdnr"]], [("CN1", "A1", 250)])
        self.assertEqual(rep["b2cs"][0]["taxable_paise"], 0)                       # the small note came off the small sale
        self.assertEqual(rep["net"]["taxable_paise"], 10000 - 5000)
        self.assertEqual(rep["net"]["igst_paise"], 500 - 250)
        h = rep["hsn"][0]
        self.assertEqual((h["qty_milli"], h["taxable_paise"]), (2000 + 1000 - 1000 - 1000, 10000 + 1000 - 5000 - 1000))

    def test_hsn_groups_and_values(self):
        rep = build([inv("A1", [line(500, 10000, 500, hsn="1001", qty=1500), line(500, 4000, 200, hsn="1001", qty=500), line(0, 3000, 0, hsn="0702", unit="kg", qty=1000)])], [], SHOP)
        got = {(h["hsn"], h["rate_bp"]): h for h in rep["hsn"]}
        self.assertEqual((got[("1001", 500)]["qty_milli"], got[("1001", 500)]["total_paise"], got[("1001", 500)]["cgst_paise"]), (2000, 14700, 350))
        self.assertEqual(got[("0702", 0)]["uqc"], "KGS")

    def test_sums_match_the_bills(self):
        invs = [inv(f"A{i}", [line(500, 1000 + i, 50 + i % 3), line(1800, 333 * i, 60 * i)], pos=("29" if i % 2 else "33")) for i in range(1, 12)]
        rep = build(invs, [], SHOP)
        tax = sum(l["tax_paise"] for i in invs for l in i["lines"])
        got = sum(r["cgst_paise"] + r["sgst_paise"] + r["igst_paise"] for r in rep["by_rate"])
        self.assertEqual(got, tax)
        self.assertEqual(sum(r["taxable_paise"] for r in rep["by_rate"]), sum(l["taxable_paise"] for i in invs for l in i["lines"]))


class ThreeBTests(unittest.TestCase):
    def test_outward_and_inter_state(self):
        rep = build([inv("A1", [line(500, 10000, 500), line(0, 3000, 0)]), inv("A2", [line(1800, 10000, 1800)], pos="29")], [], SHOP)
        b = three_b(rep, SHOP)
        self.assertEqual((b["outward_taxable"]["taxable_paise"], b["outward_taxable"]["cgst_paise"], b["outward_taxable"]["igst_paise"]), (20000, 250, 1800))
        self.assertEqual(b["nil_exempt"]["taxable_paise"], 3000)
        self.assertEqual(b["inter_state_unregistered"], [{"pos": "29", "taxable_paise": 10000, "igst_paise": 1800}])
        self.assertEqual(b["tax_payable_paise"], 250 + 250 + 1800)


class CheckTests(unittest.TestCase):
    def test_missing_things(self):
        codes = {c["code"] for c in checks([inv("A1", [line(500, 100, 5, hsn="")])], {"gstin": "", "state_code": ""})}
        self.assertEqual(codes, {"NO_SHOP_GSTIN", "NO_SHOP_STATE", "NO_HSN"})
        self.assertEqual(checks([inv("A1", [line(0, 100, 0, hsn="")])], {"gstin": "x", "state_code": "33"}), [])      # no tax, no HSN needed


if __name__ == "__main__":
    unittest.main()
