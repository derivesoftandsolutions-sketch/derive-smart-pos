from django.test import SimpleTestCase

from dsp_masters.core import (RuleError, clean_currency_code, clean_decimals, clean_hsn, clean_name, clean_symbol, clean_unit_code,
                              format_rate, parse_rate)


class RateTests(SimpleTestCase):
    def test_rates_become_basis_points_without_float_errors(self):
        for text, bp in [("5", 500), (18, 1800), ("2.5", 250), ("0", 0), ("0.05", 5), (" 12 ", 1200), ("100", 10000), ("14.00", 1400)]:
            self.assertEqual(parse_rate(text), bp, text)

    def test_bad_rates_are_refused(self):
        for bad in ("", "abc", "-1", "100.01", "1.234", 2.5, None, True, "nan", "inf", "1e2"):
            with self.assertRaises(RuleError, msg=repr(bad)):
                parse_rate(bad)

    def test_rates_read_back_cleanly(self):
        for bp, text in [(500, "5"), (250, "2.5"), (1850, "18.5"), (0, "0"), (5, "0.05"), (10000, "100")]:
            self.assertEqual(format_rate(bp), text)


class FieldTests(SimpleTestCase):
    def test_names_are_tidied_and_limited(self):
        self.assertEqual(clean_name("  Fortune   Oil "), "Fortune Oil")
        for bad in ("", "   ", None, 5, "x" * 81):
            with self.assertRaises(RuleError, msg=repr(bad)):
                clean_name(bad)

    def test_unit_code_is_short_lower_case_letters(self):
        self.assertEqual(clean_unit_code(" KG "), "kg")
        for bad in ("", "k g", "kg1", "abcdefghi", None, "₹"):
            with self.assertRaises(RuleError, msg=repr(bad)):
                clean_unit_code(bad)

    def test_decimals_are_a_small_whole_number(self):
        self.assertEqual((clean_decimals(0), clean_decimals("3"), clean_decimals(2)), (0, 3, 2))
        for bad in (4, "-1", "1.5", True, None, 2.0):
            with self.assertRaises(RuleError, msg=repr(bad)):
                clean_decimals(bad)

    def test_hsn_has_4_6_or_8_digits_or_is_empty(self):
        self.assertEqual((clean_hsn(""), clean_hsn(None), clean_hsn("1512"), clean_hsn(" 15121990 ")), ("", "", "1512", "15121990"))
        for bad in ("151", "15123", "abcd", "1512 99"):
            with self.assertRaises(RuleError, msg=bad):
                clean_hsn(bad)

    def test_currency_code_and_symbol(self):
        self.assertEqual(clean_currency_code(" inr "), "INR")
        self.assertEqual(clean_symbol(" ₹ "), "₹")
        for bad in ("IN", "INRR", "1NR", "", None):
            with self.assertRaises(RuleError, msg=repr(bad)):
                clean_currency_code(bad)
        for bad in ("", "a b", "abcde", None):
            with self.assertRaises(RuleError, msg=repr(bad)):
                clean_symbol(bad)
