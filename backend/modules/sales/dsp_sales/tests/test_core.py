from django.test import SimpleTestCase

from dsp_sales.core import Line, bill_totals, discount_paise, make_number, round_div


class OfferMathTests(SimpleTestCase):
    """The same numbers are checked in the web screen's billing code (frontend/src/lib/billing.ts)."""
    LINES = [Line(10000, 2000, 500, False), Line(5000, 1000, 1200, True)]    # 200.00 + 50.00, GST 5% on top / 12% inside

    def test_offers_come_off_before_the_bill_discount_and_gst(self):
        t = bill_totals(self.LINES, 2500, [5000, 0])      # 50.00 off line 1 by an offer; then 25.00 off what is left (150 + 50)
        self.assertEqual((t.subtotal, t.discount), (25000, 7500))
        self.assertEqual(t.lines[0].discount, 5000 + 1875)  # offer + 3/4 of the bill discount
        self.assertEqual(t.lines[1].discount, 625)
        self.assertEqual(sum(r.total for r in t.lines), t.total)

    def test_offer_never_passes_the_line_and_no_offers_changes_nothing(self):
        self.assertEqual(bill_totals(self.LINES, 0, [99999, 0]).lines[0].total, 0)
        self.assertEqual(bill_totals(self.LINES, 700, [0, 0]), bill_totals(self.LINES, 700))


class BillMathTests(SimpleTestCase):
    # The same numbers are checked on the screen (frontend/src/lib/billing.ts): 2 x 105 with GST inside, 1 x 200 with GST on top, both 5%.
    LINES = [Line(10500, 2000, 500, True), Line(20000, 1000, 500, False)]

    def test_no_discount(self):
        t = bill_totals(self.LINES, 0)
        self.assertEqual((t.subtotal, t.tax, t.total), (41000, 2000, 42000))

    def test_ten_percent_is_shared_over_the_lines_and_gst_follows(self):
        d = discount_paise("percent", "10", 41000)
        self.assertEqual(d, 4100)
        t = bill_totals(self.LINES, d)
        self.assertEqual([r.discount for r in t.lines], [2100, 2000])
        self.assertEqual((t.discount, t.tax, t.total), (4100, 1800, 37800))

    def test_remainder_goes_to_the_last_line_and_shares_add_up(self):
        lines = [Line(333, 1000, 0, True)] * 3
        t = bill_totals(lines, 100)
        self.assertEqual(sum(r.discount for r in t.lines), 100)
        self.assertEqual(t.total, 999 - 100)

    def test_discount_rules(self):
        self.assertEqual(discount_paise("amount", "12.50", 5000), 1250)
        self.assertEqual(discount_paise("amount", "999", 5000), 5000)  # never more than the bill
        self.assertEqual(discount_paise("percent", "100", 5000), 5000)
        self.assertEqual(discount_paise("percent", "250", 5000), 5000)
        self.assertEqual(discount_paise("amount", "", 5000), 0)
        self.assertEqual(discount_paise("amount", None, 5000), 0)
        for bad in ("abc", "-5", "1.234", "1e2"):
            with self.assertRaises(ValueError, msg=bad):
                discount_paise("amount", bad, 5000)
        with self.assertRaises(ValueError):
            discount_paise("weird", "5", 5000)

    def test_rounding_is_half_up(self):
        self.assertEqual((round_div(1, 2), round_div(3, 2), round_div(5, 10), round_div(4, 10)), (1, 2, 1, 0))
        self.assertEqual(bill_totals([Line(1, 500, 0, True)], 0).subtotal, 1)  # 0.5 paise rounds up

    def test_empty_bill_and_number_format(self):
        t = bill_totals([], 0)
        self.assertEqual((t.subtotal, t.total, t.lines), (0, 0, []))
        self.assertEqual(make_number("INV", 7, 5), "INV00007")
