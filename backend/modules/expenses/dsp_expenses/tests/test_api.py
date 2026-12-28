import json
import uuid

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_expenses.django_app import service


@override_settings(ROOT_URLCONF="dsp_expenses.tests.urls", EXPENSES_AUDIT_SINK="dsp_audit.django_app.sink.record")
class ExpenseApiTests(TestCase):
    def put(self, month, sheet):
        return self.client.put("/api/expenses/", data=json.dumps({"month": month, "sheet": sheet}), content_type="application/json")

    def test_save_and_read_back(self):
        r = self.put("2026-11", {"rent": 500000, "labor": 200000, "custom": [{"name": "Washroom", "amount_paise": 30000}]})
        self.assertEqual(r.status_code, 200, r.content)
        d = self.client.get("/api/expenses/?month=2026-11").json()
        self.assertEqual((d["sheet"]["rent"], d["saved"], d["source_month"]), (500000, True, "2026-11"))
        self.assertTrue(AuditEntry.objects.filter(action="expenses.saved").exists())

    def test_a_new_month_carries_the_last_one_forward(self):
        self.put("2026-09", {"rent": 400000})
        self.put("2026-11", {"rent": 500000})
        self.assertEqual(self.client.get("/api/expenses/?month=2026-10").json()["sheet"]["rent"], 400000)   # September's rent
        d = self.client.get("/api/expenses/?month=2026-12").json()
        self.assertEqual((d["sheet"]["rent"], d["saved"], d["source_month"]), (500000, False, "2026-11"))
        self.assertEqual(self.client.get("/api/expenses/?month=2026-08").json()["sheet"]["rent"], 0)        # nothing before September

    def test_bad_values_are_refused(self):
        self.assertEqual(self.put("2026-11", {"rent": -5}).status_code, 400)
        self.assertEqual(self.put("nov", {"rent": 5}).status_code, 400)
        self.assertEqual(self.put("2026-11", {"unit_rates": [{"category_id": str(uuid.uuid4()), "name": "", "rate_paise": 5}]}).status_code, 400)

    def test_locked_plan(self):
        with override_settings(EXPENSES_FEATURE_CHECK="dsp_expenses.tests.test_api.nothing"):
            self.assertEqual(self.client.get("/api/expenses/").status_code, 403)


def nothing(key):
    return False
