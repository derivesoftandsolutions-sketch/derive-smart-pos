import json

from django.db.models import Sum
from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_customers.django_app.models import CreditEntry, Customer


@override_settings(ROOT_URLCONF="dsp_customers.tests.urls", CUSTOMERS_AUDIT_SINK="dsp_audit.django_app.sink.record")
class CustomerCase(TestCase):
    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get("/api/customers/" + path)
        return getattr(self.client, method)("/api/customers/" + path, data=json.dumps(body or {}), content_type="application/json")

    def make(self, name="Ravi Kumar", **kw):
        r = self.call("post", "", {"name": name, **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["customer"]


class CustomerTests(CustomerCase):
    def test_create_find_and_duplicate_phone(self):
        c = self.make(phone="98765 43210", credit_limit_paise=500000)
        self.assertEqual((c["phone"], c["balance_paise"], c["credit_limit_paise"]), ("9876543210", 0, 500000))
        self.assertEqual(self.call("post", "", {"name": "Other", "phone": "9876543210"}).status_code, 409)
        self.assertEqual(self.call("post", "", {"name": "X"}).status_code, 400)
        self.assertEqual(self.call("get", "?q=9876").json()["total"], 1)
        self.assertEqual(self.call("get", "?q=nobody").json()["total"], 0)
        self.assertTrue(AuditEntry.objects.filter(action="customer.created").exists())

    def test_update_hide_and_list_filters(self):
        c = self.make()
        r = self.call("patch", f"{c['id']}/", {"name": "Ravi K", "credit_limit_paise": 100000})
        self.assertEqual((r.status_code, r.json()["customer"]["name"]), (200, "Ravi K"))
        self.call("patch", f"{c['id']}/", {"is_active": False})
        self.assertEqual(self.call("get", "").json()["total"], 0)
        self.assertEqual(self.call("get", "?active=all").json()["total"], 1)
        self.assertEqual(self.call("patch", f"{c['id']}/", {"is_active": "no"}).status_code, 400)

    def test_payment_adjust_and_statement(self):
        c = self.make()
        from dsp_customers.django_app.service import post_entry
        post_entry(c["id"], "sale", 50000, ref="INV00001")
        r = self.call("post", f"payment/{c['id']}/", {"amount_paise": 20000, "method": "upi", "note": "part"})
        self.assertEqual((r.status_code, r.json()["customer"]["balance_paise"]), (200, 30000))
        self.assertEqual([e["kind"] for e in r.json()["entries"]], ["payment", "sale"])
        self.assertEqual(self.call("post", f"payment/{c['id']}/", {"amount_paise": 0, "method": "cash"}).status_code, 400)
        self.assertEqual(self.call("post", f"payment/{c['id']}/", {"amount_paise": 100, "method": "gold"}).status_code, 400)
        self.assertEqual(self.call("post", f"adjust/{c['id']}/", {"amount_paise": -30000}).status_code, 400)       # a reason is needed
        r = self.call("post", f"adjust/{c['id']}/", {"amount_paise": -30000, "note": "written off"})
        self.assertEqual(r.json()["customer"]["balance_paise"], 0)
        self.assertEqual(self.call("get", "?due=1").json()["total_due_paise"], 0)

    def test_balance_always_equals_the_entries_and_total_due(self):
        a, b = self.make("Asha"), self.make("Bala")
        from dsp_customers.django_app.service import post_entry
        post_entry(a["id"], "sale", 70000)
        post_entry(b["id"], "sale", 30000)
        self.call("post", f"payment/{b['id']}/", {"amount_paise": 10000, "method": "cash"})
        for c in Customer.objects.all():
            self.assertEqual(c.balance_paise, c.entries.aggregate(t=Sum("amount_paise"))["t"] or 0)
        d = self.call("get", "?due=1").json()
        self.assertEqual((d["total_due_paise"], [c["name"] for c in d["customers"]]), (90000, ["Asha", "Bala"]))   # most owed first
        self.assertEqual(CreditEntry.objects.count(), 3)

    def test_credit_limit_check(self):
        from dsp_customers.django_app.service import CustomersError, check_can_owe, post_entry
        c = self.make(credit_limit_paise=100000)
        post_entry(c["id"], "sale", 80000)
        from django.db import transaction
        with transaction.atomic():
            with self.assertRaises(CustomersError) as ctx:
                check_can_owe(c["id"], 30000)
        self.assertEqual(ctx.exception.code, "CREDIT_LIMIT")
        self.assertIn("₹200.00 is still free", ctx.exception.message)
        with transaction.atomic():
            check_can_owe(c["id"], 20000)           # exactly at the limit is fine

    def test_locked_plan(self):
        with override_settings(CUSTOMERS_FEATURE_CHECK="dsp_customers.tests.test_api.nothing"):
            self.assertEqual(self.call("get", "").status_code, 403)


def nothing(key):
    return False


class CustomerEmailTests(CustomerCase):
    def test_email_is_optional_cleaned_and_searchable(self):
        c = self.make("Asha", email="  Asha@Shop.IN ")
        self.assertEqual(c["email"], "asha@shop.in")
        self.assertEqual(self.make("Bina")["email"], "")
        self.assertEqual(self.call("post", "", {"name": "Bad", "email": "not-an-email"}).status_code, 400)
        self.assertEqual([x["name"] for x in self.call("get", "?q=shop.in").json()["customers"]], ["Asha"])
        self.assertEqual(self.call("patch", f"{c['id']}/", {"email": ""}).json()["customer"]["email"], "")
