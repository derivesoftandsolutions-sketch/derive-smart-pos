import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry


def deny_scan(key):
    return key != "pos_scan"


@override_settings(ROOT_URLCONF="dsp_store.tests.urls", STORE_AUDIT_SINK="dsp_audit.django_app.sink.record", STORE_FEATURE_CHECK="")
class PosOptionTests(TestCase):
    def call(self, method, body=None):
        if method == "get":
            return self.client.get("/api/store/pos-options/")
        return self.client.patch("/api/store/pos-options/", data=json.dumps(body), content_type="application/json")

    def test_all_on_by_default_and_can_be_switched_off_and_on(self):
        o = self.call("get").json()["options"]
        self.assertEqual(o["pos_scan"], {"allowed": True, "enabled": True})
        r = self.call("patch", {"pos_scan": False}).json()["options"]
        self.assertEqual((r["pos_scan"]["enabled"], r["pos_image_view"]["enabled"]), (False, True))
        self.assertTrue(self.call("patch", {"pos_scan": True}).json()["options"]["pos_scan"]["enabled"])
        self.assertEqual(AuditEntry.objects.filter(action="store.pos_options_changed").count(), 2)

    @override_settings(STORE_FEATURE_CHECK="dsp_store.tests.test_options.deny_scan")
    def test_a_plan_lock_shows_the_option_but_off_and_refuses_enabling(self):
        o = self.call("get").json()["options"]
        self.assertEqual((o["pos_scan"], o["pos_image_view"]), ({"allowed": False, "enabled": False}, {"allowed": True, "enabled": True}))
        r = self.call("patch", {"pos_scan": True})
        self.assertEqual((r.status_code, r.json()["code"]), (403, "FEATURE_LOCKED"))
        self.assertEqual(self.call("patch", {"pos_scan": False}).status_code, 200)  # turning off what is off is harmless

    def test_unlocking_restores_the_shops_own_choice(self):
        self.call("patch", {"pos_scan": True})
        with override_settings(STORE_FEATURE_CHECK="dsp_store.tests.test_options.deny_scan"):
            self.assertFalse(self.call("get").json()["options"]["pos_scan"]["enabled"])
        self.assertTrue(self.call("get").json()["options"]["pos_scan"]["enabled"])

    def test_bad_input(self):
        for bad in ({"nope": True}, {"pos_scan": "yes"}):
            self.assertEqual(self.call("patch", bad).status_code, 400, bad)
