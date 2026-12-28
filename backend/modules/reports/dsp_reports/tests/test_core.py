from datetime import date

from django.test import SimpleTestCase

from dsp_reports.core import csv_lines, parse_period, qty_text, rupees

TODAY = date(2026, 11, 24)


class PeriodTests(SimpleTestCase):
    def test_default_is_last_30_days(self):
        self.assertEqual(parse_period("", "", TODAY), (date(2026, 10, 26), TODAY))

    def test_swapped_wrong_and_too_long(self):
        self.assertEqual(parse_period("2026-11-20", "2026-11-10", TODAY), (date(2026, 11, 10), date(2026, 11, 20)))
        self.assertEqual(parse_period("nope", "2026-11-10", TODAY), (date(2026, 10, 12), date(2026, 11, 10)))
        start, end = parse_period("2020-01-01", "2026-11-24", TODAY)
        self.assertEqual((end - start).days, 365)


class FormatTests(SimpleTestCase):
    def test_money_and_quantity(self):
        self.assertEqual((rupees(31500), rupees(-5), rupees(0)), ("315.00", "-0.05", "0.00"))
        self.assertEqual((qty_text(2000), qty_text(1500), qty_text(250)), ("2", "1.5", "0.25"))

    def test_csv_shapes(self):
        day = [{"date": "2026-11-24", "bills": 3, "cancelled": 1, "discount_paise": 0, "tax_paise": 1500, "total_paise": 31500, "profit_paise": 9000, "unknown_lines": 0}]
        self.assertEqual(csv_lines(day, "day", True)[1], ["2026-11-24", "3", "1", "0.00", "15.00", "315.00", "90.00", "0"])
        self.assertEqual(len(csv_lines(day, "day", False)[0]), 6)
