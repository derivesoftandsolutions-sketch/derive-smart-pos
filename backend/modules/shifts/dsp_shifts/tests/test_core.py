from django.test import SimpleTestCase

from dsp_shifts.core import clean_note, clean_paise, difference, expected_cash, verdict


class CoreTests(SimpleTestCase):
    def test_expected_cash(self):
        self.assertEqual(expected_cash(opening=100_00, cash_sales=500_00, cash_payments=50_00, moves_in=20_00, cash_cancelled=30_00, cash_refunded=10_00, moves_out=40_00), 590_00)

    def test_difference_and_verdict(self):
        self.assertEqual((difference(590_00, 600_00), verdict(-10_00), verdict(5), verdict(0)), (-10_00, "short", "extra", "exact"))

    def test_cleaners(self):
        self.assertEqual(clean_paise(0, "x"), 0)
        for bad in (-1, 1.5, "5", None, True, 10**11):
            with self.assertRaises(ValueError):
                clean_paise(bad, "x")
        with self.assertRaises(ValueError):
            clean_paise(0, "x", allow_zero=False)
        self.assertEqual(clean_note("  ok then "), "ok then")
        self.assertEqual(clean_note("", required=False), "")
        with self.assertRaises(ValueError):
            clean_note("ab")
