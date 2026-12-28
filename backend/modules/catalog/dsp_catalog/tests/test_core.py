from django.test import SimpleTestCase

from dsp_catalog.core import (RuleError, clean_code, clean_hsn, clean_name, clean_prefix, make_code, format_qty, is_low, parse_qty,
                              parse_rupees)


class MoneyTests(SimpleTestCase):
    def test_rupees_become_whole_paise_without_float_errors(self):
        for text, paise in [("49.50", 4950), ("0", 0), (49, 4900), ("1,299.99", 129999), ("0.1", 10), (" 7 ", 700), ("19.90", 1990)]:
            self.assertEqual(parse_rupees(text), paise, text)

    def test_bad_prices_are_refused(self):
        for bad in ("", "abc", "-1", "1.234", 4.5, None, True, "1e3000", "nan", "inf", "99999999999"):
            with self.assertRaises(RuleError, msg=repr(bad)):
                parse_rupees(bad)


class QuantityTests(SimpleTestCase):
    def test_units_decide_the_decimals(self):
        self.assertEqual(parse_qty("2.5", "kg"), 2500)
        self.assertEqual(parse_qty("0.125", "l"), 125)
        self.assertEqual(parse_qty("3", "pcs"), 3000)
        self.assertEqual(parse_qty("1.25", "m"), 1250)
        for unit, bad in [("pcs", "2.5"), ("kg", "1.2345"), ("g", "0.5"), ("m", "0.001")]:
            with self.assertRaises(RuleError, msg=f"{unit} {bad}"):
                parse_qty(bad, unit)

    def test_signed_only_when_asked(self):
        self.assertEqual(parse_qty("-2", "pcs", signed=True), -2000)
        with self.assertRaises(RuleError):
            parse_qty("-2", "pcs")
        for bad in ("", "x", 1.5, None, "nan", "99999999"):
            with self.assertRaises(RuleError, msg=repr(bad)):
                parse_qty(bad, "pcs")
        with self.assertRaises(RuleError):
            parse_qty("1", "bag")

    def test_format_round_trips(self):
        for milli, text in [(2500, "2.5"), (12000, "12"), (-500, "-0.5"), (0, "0"), (1, "0.001"), (125, "0.125")]:
            self.assertEqual(format_qty(milli), text)


class FieldTests(SimpleTestCase):
    def test_names_codes_hsn(self):
        self.assertEqual(clean_name("  Sunflower   Oil 1L "), "Sunflower Oil 1L")
        for bad in ("", "   ", "x" * 121):
            with self.assertRaises(RuleError):
                clean_name(bad)
        self.assertIsNone(clean_code("  ", "c"))
        self.assertEqual(clean_code("A-1", "c"), "A-1")
        for bad in ("a b", "x" * 41):
            with self.assertRaises(RuleError):
                clean_code(bad, "c")
        self.assertEqual((clean_hsn(""), clean_hsn("1514"), clean_hsn("15141100")), ("", "1514", "15141100"))
        for bad in ("12", "12345", "ab12"):
            with self.assertRaises(RuleError):
                clean_hsn(bad)

    def test_low_stock_uses_the_product_level_else_the_default(self):
        self.assertTrue(is_low(True, 20_000, None, 20_000))
        self.assertFalse(is_low(True, 20_001, None, 20_000))
        self.assertTrue(is_low(True, 3_000, 5_000, 20_000))
        self.assertFalse(is_low(True, 6_000, 5_000, 20_000))
        self.assertFalse(is_low(False, 0, None, 20_000))  # not tracked: never low


class ScanCodeFormatTests(SimpleTestCase):
    def test_codes_are_prefix_plus_padded_number(self):
        self.assertEqual((make_code("P", 1), make_code("OIL", 42), make_code("", 7), make_code("P", 123456789)), ("P00000001", "OIL00000042", "00000007", "P123456789"))

    def test_prefix_is_short_and_upper_case(self):
        self.assertEqual((clean_prefix(" oil "), clean_prefix(""), clean_prefix(None), clean_prefix("A1")), ("OIL", "", "", "A1"))
        for bad in ("TOOLONGX", "a b", "-", "₹"):
            with self.assertRaises(RuleError, msg=bad):
                clean_prefix(bad)
