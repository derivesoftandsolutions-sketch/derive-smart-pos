from datetime import date
from unittest import TestCase

from dsp_offers.core import RuleError, clean_bp, clean_code, coupon_amount, evaluate_lines, line_discount, status_of


def line(pid="p1", cat="c1", qty=1000, price=10000):
    return {"product_id": pid, "category_id": cat, "qty_milli": qty, "price_paise": price, "gross_paise": (price * qty + 500) // 1000}


def offer(kind, scope="all", ids=(), **kw):
    return {"id": "o", "name": "x", "kind": kind, "percent_bp": 0, "amount_paise": 0, "buy_qty": 0, "free_qty": 0, "scope": scope, "scope_ids": list(ids), **kw}


class OfferMathTests(TestCase):
    def test_percent_and_amount(self):
        self.assertEqual(line_discount(offer("percent", percent_bp=1000), line(qty=3000)), 3000)          # 10% of 300.00
        self.assertEqual(line_discount(offer("amount", amount_paise=500), line(qty=3000)), 1500)          # 5.00 off each of 3
        self.assertEqual(line_discount(offer("amount", amount_paise=99999), line(qty=2000)), 20000)       # never more than the price

    def test_buy_x_get_y_free(self):
        o = offer("bxgy", buy_qty=2, free_qty=1)
        self.assertEqual(line_discount(o, line(qty=2000)), 0)
        self.assertEqual(line_discount(o, line(qty=3000)), 10000)                                          # one of three free
        self.assertEqual(line_discount(o, line(qty=5000)), 10000)
        self.assertEqual(line_discount(o, line(qty=6000)), 20000)
        self.assertEqual(line_discount(o, line(qty=2500)), 0)                                              # part units do not count

    def test_scope_and_best_offer_wins(self):
        offers = [offer("percent", percent_bp=500, id="a") | {"id": "a"}, offer("percent", "category", ["c1"], percent_bp=2000) | {"id": "b"},
                  offer("percent", "product", ["p9"], percent_bp=5000) | {"id": "c"}]
        out = evaluate_lines(offers, [line("p1", "c1"), line("p2", "c2"), line("p9", "c3")])
        self.assertEqual([(d, o["id"]) for d, o in out], [(2000, "b"), (500, "a"), (5000, "c")])

    def test_no_offer(self):
        self.assertEqual(evaluate_lines([], [line()]), [(0, None)])

    def test_coupon_amounts(self):
        pct = {"kind": "percent", "percent_bp": 1000, "amount_paise": 0, "max_discount_paise": 5000}
        self.assertEqual(coupon_amount(pct, 20000), 2000)
        self.assertEqual(coupon_amount(pct, 100000), 5000)       # capped
        self.assertEqual(coupon_amount({"kind": "amount", "percent_bp": 0, "amount_paise": 15000, "max_discount_paise": 0}, 9000), 9000)   # never past the bill

    def test_status_and_cleaning(self):
        d = date(2026, 11, 24)
        self.assertEqual([status_of(True, None, None, d), status_of(False, None, None, d), status_of(True, date(2026, 12, 1), None, d), status_of(True, None, date(2026, 11, 1), d)],
                         ["running", "off", "scheduled", "expired"])
        self.assertEqual(clean_bp("12.5", "x"), 1250)
        for bad in ("0", "101", "abc", "1.234", None):
            with self.assertRaises(RuleError):
                clean_bp(bad, "x")
        self.assertEqual(clean_code(" diwali10 "), "DIWALI10")
        with self.assertRaises(RuleError):
            clean_code("a b")
