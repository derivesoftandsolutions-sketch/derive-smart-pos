from django.test import SimpleTestCase

from dsp_returns.core import clean_reason, make_number, share, split_refund


class CoreTests(SimpleTestCase):
    def test_returns_of_one_line_add_up_exactly(self):
        # 3 units, a line total of 100 paise: 33 + 34 + 33, never 99 or 101
        parts, before = [], 0
        for q in (1, 1, 1):
            parts.append(share(100, before, q, 3))
            before += q
        self.assertEqual(sum(parts), 100)

    def test_full_return_is_the_whole_line(self):
        self.assertEqual(share(12345, 0, 7, 7), 12345)

    def test_split_refund(self):
        self.assertEqual(split_refund(500, 300), (300, 200))
        self.assertEqual(split_refund(500, 900), (500, 0))
        self.assertEqual(split_refund(500, 0), (0, 500))
        self.assertEqual(split_refund(500, -10), (0, 500))

    def test_number_and_reason(self):
        self.assertEqual(make_number(7), "CN00007")
        self.assertEqual(clean_reason("  broken seal "), "broken seal")
        for bad in ("", "ab", None, "x" * 201):
            with self.assertRaises(ValueError):
                clean_reason(bad)
