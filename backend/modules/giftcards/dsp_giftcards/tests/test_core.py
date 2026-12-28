import datetime as dt
import unittest

from dsp_giftcards.core import RuleError, add_months, clean_amount, clean_code, new_code, show_code


class CoreTests(unittest.TestCase):
    def test_codes(self):
        c = new_code()
        self.assertEqual((len(c), c[:2]), (10, "GC"))
        self.assertTrue(set(c[2:]) <= set("ABCDEFGHJKLMNPQRSTUVWXYZ23456789"))
        self.assertEqual(clean_code(" gc7k-2m9q xa "), "GC7K2M9QXA")
        self.assertEqual(show_code("GC7K2M9QXA"), "GC7K-2M9Q-XA")
        for bad in ("", "ab", "a b!", None, 5):
            with self.assertRaises(RuleError):
                clean_code(bad)

    def test_amounts(self):
        self.assertEqual(clean_amount(50000), 50000)
        for bad in (0, 99, 10_000_001, True, "5", 1.5):
            with self.assertRaises(RuleError):
                clean_amount(bad)
        self.assertEqual(clean_amount(-500, signed=True), -500)
        with self.assertRaises(RuleError):
            clean_amount(0, signed=True)

    def test_months(self):
        self.assertEqual(add_months(dt.date(2026, 1, 31), 1), dt.date(2026, 2, 28))
        self.assertEqual(add_months(dt.date(2026, 12, 15), 12), dt.date(2027, 12, 15))
        self.assertEqual(add_months(dt.date(2026, 11, 30), 3), dt.date(2027, 2, 28))


if __name__ == "__main__":
    unittest.main()
