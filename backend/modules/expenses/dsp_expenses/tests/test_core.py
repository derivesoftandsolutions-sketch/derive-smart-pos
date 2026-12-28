import uuid

from django.test import SimpleTestCase

from dsp_expenses.core import RuleError, clean_month, clean_sheet

CAT = str(uuid.uuid4())


class SheetTests(SimpleTestCase):
    def test_clean_sheet(self):
        s = clean_sheet({"rent": 500000, "electricity": 120000, "custom": [{"name": "  Washroom  charges ", "amount_paise": 30000}],
                         "unit_rates": [{"category_id": CAT, "name": "Edible Oil", "rate_paise": 1000}]})
        self.assertEqual((s["rent"], s["labor"], s["custom"][0]["name"], s["unit_rates"][0]["rate_paise"]), (500000, 0, "Washroom charges", 1000))

    def test_refuses_bad_input(self):
        bad = [{"rent": -1}, {"rent": 1.5}, {"rent": True}, {"rent": 10**10}, {"nope": 1}, {"custom": [{"name": "", "amount_paise": 1}]},
               {"custom": [{"name": "Shop rent", "amount_paise": 1}]}, {"custom": [{"name": "A", "amount_paise": 1}, {"name": "a", "amount_paise": 2}]},
               {"unit_rates": [{"category_id": "x", "name": "A", "rate_paise": 1}]}, {"unit_rates": [{"category_id": CAT, "name": "A", "rate_paise": 1}] * 2},
               {"custom": [{"name": "x", "amount_paise": 1}] * 21}, "text"]
        for data in bad:
            with self.assertRaises(RuleError, msg=data):
                clean_sheet(data)

    def test_month(self):
        self.assertEqual(clean_month("2026-11"), "2026-11")
        for bad in ("2026-13", "2026-1", "", None, "x"):
            with self.assertRaises(RuleError):
                clean_month(bad)


class TargetTests(SimpleTestCase):
    def sheet(self, **kw):
        return {"rent": 700000, "labor": 300000, "custom": [{"name": "Washroom", "amount_paise": 30000}], **kw}

    def test_clean_and_resolve(self):
        from dsp_expenses.core import resolve_targets
        s = clean_sheet(self.sheet(targets=[{"source": "rent"}, {"source": "custom:washroom"}, {"source": "own", "name": "Shop loan", "amount_paise": 10000000}]))
        self.assertEqual([t["name"] for t in s["targets"]], ["Shop rent", "Washroom", "Shop loan"])
        r = resolve_targets(s)
        self.assertEqual([(t["key"], t["monthly_paise"]) for t in r], [("rent", 700000), ("custom:washroom", 30000), ("own:shop loan", 10000000)])
        s["rent"] = 0
        self.assertEqual([t["name"] for t in resolve_targets(s)], ["Washroom", "Shop loan"])      # nothing to cover when the amount is 0

    def test_refusals(self):
        bad = [[{"source": "nope"}], [{"source": "custom:missing"}], [{"source": "rent"}, {"source": "rent"}], [{"source": "own", "name": "", "amount_paise": 5}],
               [{"source": "own", "name": "Loan", "amount_paise": 0}], [{"source": "own", "name": "Loan", "amount_paise": 5}, {"source": "own", "name": "loan", "amount_paise": 6}], "x"]
        for targets in bad:
            with self.assertRaises(RuleError, msg=targets):
                clean_sheet(self.sheet(targets=targets))
