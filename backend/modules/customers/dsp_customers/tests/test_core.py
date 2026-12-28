from django.test import SimpleTestCase

from dsp_customers.core import RuleError, clean_method, clean_name, clean_paise, clean_phone


class RuleTests(SimpleTestCase):
    def test_phone(self):
        self.assertEqual(clean_phone("98765 43210"), "9876543210")
        self.assertEqual(clean_phone("+91 98765-43210"), "9876543210")
        self.assertEqual(clean_phone("09876543210"), "9876543210")
        self.assertEqual(clean_phone(""), "")
        for bad in ("12345", "5876543210", "98765432101", "abc"):
            with self.assertRaises(RuleError):
                clean_phone(bad)

    def test_name_amount_method(self):
        self.assertEqual(clean_name("  Ravi   Kumar "), "Ravi Kumar")
        for bad in ("", "R", "x" * 81, None):
            with self.assertRaises(RuleError):
                clean_name(bad)
        self.assertEqual(clean_paise(500, "x"), 500)
        for bad in (-1, 1.5, True, "5", 10**10):
            with self.assertRaises(RuleError):
                clean_paise(bad, "x")
        with self.assertRaises(RuleError):
            clean_paise(0, "x", allow_zero=False)
        self.assertEqual(clean_paise(-300, "x", signed=True), -300)
        self.assertEqual(clean_method("upi"), "upi")
        with self.assertRaises(RuleError):
            clean_method("cheque")
