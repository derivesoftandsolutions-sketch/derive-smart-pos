import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_store.core import gstin_check_char


@override_settings(ROOT_URLCONF="dsp_store.tests.urls", STORE_AUDIT_SINK="dsp_audit.django_app.sink.record")
class StoreApiTests(TestCase):
    def call(self, method, body=None):
        if method == "get":
            return self.client.get("/api/store/")
        return getattr(self.client, method)("/api/store/", data=json.dumps(body or {}), content_type="application/json")

    def test_empty_until_saved_then_partial_updates(self):
        s = self.call("get").json()["store"]
        self.assertEqual((s["name"], s["complete"]), ("", False))
        r = self.call("patch", {"name": "  Root   and Seed ", "address": "12 Market Road", "state_code": "27", "phone": "98765 43210"})
        self.assertEqual(r.status_code, 200, r.content)
        s = r.json()["store"]
        self.assertEqual((s["name"], s["state_name"], s["phone"], s["complete"]), ("Root and Seed", "Maharashtra", "9876543210", True))
        self.call("patch", {"footer": "Thank you"})
        s = self.call("get").json()["store"]
        self.assertEqual((s["name"], s["footer"]), ("Root and Seed", "Thank you"))

    def test_business_type_defaults_to_reseller_and_only_two_choices(self):
        self.assertEqual(self.call("get").json()["store"]["business_type"], "reseller")
        self.assertEqual(self.call("patch", {"business_type": "manufacturer"}).json()["store"]["business_type"], "manufacturer")
        self.assertEqual(self.call("patch", {"business_type": "bank"}).status_code, 400)
        self.assertEqual(self.call("get").json()["store"]["business_type"], "manufacturer")

    def test_gstin_fills_the_state_and_must_agree_with_it(self):
        g = "29AABCT1332L1Z"; g += gstin_check_char(g)
        s = self.call("patch", {"gstin": g}).json()["store"]
        self.assertEqual((s["gstin"], s["state_code"]), (g, "29"))
        r = self.call("patch", {"state_code": "27"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "GSTIN_STATE"))
        self.assertEqual(self.call("get").json()["store"]["state_code"], "29")
        self.assertEqual(self.call("patch", {"gstin": "29AABCT1332L1ZZ"}).json()["code"], "BAD_GSTIN")
        self.assertEqual(self.call("patch", {"gstin": ""}).status_code, 200)

    def test_bad_values_refused_and_nothing_saved(self):
        for bad in ({"pincode": "12"}, {"email": "x"}, {"upi_id": "x"}, {"name": "x" * 81}, {"terms": "x" * 2001}, {"name": 5}):
            self.assertEqual(self.call("patch", bad).status_code, 400, bad)
        self.assertEqual(self.call("get").json()["store"]["name"], "")

    def test_changes_are_audited_without_the_long_terms_text(self):
        self.call("patch", {"name": "A", "terms": "Goods once sold are not taken back."})
        self.call("patch", {"name": "A"})  # nothing changed: no second entry
        entries = list(AuditEntry.objects.filter(action="store.updated"))
        self.assertEqual(len(entries), 1)
        d = entries[0].detail
        self.assertTrue(d["terms_changed"])
        self.assertNotIn("terms", d["changes"])

    def test_address_keeps_its_line_breaks(self):
        s = self.call("patch", {"address": "12 Market Road\nNear Bus Stand"}).json()["store"]
        self.assertEqual(s["address"], "12 Market Road\nNear Bus Stand")

    def test_shop_code_is_tidied_and_checked(self):
        self.assertEqual(self.call("patch", {"code_prefix": " rs "}).json()["store"]["code_prefix"], "RS")
        for bad in ("R S", "R-S", "TOOLONG1", 5):
            self.assertEqual(self.call("patch", {"code_prefix": bad}).status_code, 400, bad)
        self.assertEqual(self.call("patch", {"code_prefix": ""}).json()["store"]["code_prefix"], "")

    def test_states_list(self):
        r = self.client.get("/api/store/states/").json()["states"]
        self.assertIn({"code": "27", "name": "Maharashtra"}, r)
