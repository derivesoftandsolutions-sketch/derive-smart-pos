from django.test import SimpleTestCase

from dsp_loyalty.core import earned_points, max_redeemable


class RuleTests(SimpleTestCase):
    def test_earned(self):
        self.assertEqual(earned_points(150_000, 1), 15)        # Rs.1500 at 1 point per Rs.100
        self.assertEqual(earned_points(149_999, 1), 14)
        self.assertEqual(earned_points(99_99, 1), 0)
        self.assertEqual(earned_points(150_000, 0), 0)
        self.assertEqual(earned_points(-5, 1), 0)

    def test_max_redeemable(self):
        # balance 500, bill Rs.1000, 1 point = Rs.1, at most 50% of the bill, smallest use 50
        self.assertEqual(max_redeemable(500, 100_000, 100, 5000, 50), 500)
        self.assertEqual(max_redeemable(800, 100_000, 100, 5000, 50), 500)    # 50% of the bill
        self.assertEqual(max_redeemable(30, 100_000, 100, 5000, 50), 0)       # below the smallest use
        self.assertEqual(max_redeemable(0, 100_000, 100, 5000, 50), 0)
