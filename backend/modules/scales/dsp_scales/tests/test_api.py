import json
import uuid

from django.test import TestCase, override_settings


@override_settings(ROOT_URLCONF="dsp_scales.tests.urls", SCALES_AUDIT_SINK="")
class SettingsTests(TestCase):
    def patch(self, body):
        return self.client.patch("/api/scales/settings/", data=json.dumps(body), content_type="application/json")

    def test_defaults_are_off_and_both_modes(self):
        s = self.client.get("/api/scales/settings/").json()
        self.assertEqual((s["enabled"], s["mode"], s["connection"], s["baud"], s["parity"], s["pins"]), (False, "both", "serial", 9600, "none", []))

    def test_save_and_read_back(self):
        r = self.patch({"enabled": True, "mode": "basket", "baud": 4800, "parity": "even", "unit": "g", "pins": [str(uuid.uuid4())]})
        self.assertEqual(r.status_code, 200, r.content)
        s = self.client.get("/api/scales/settings/").json()
        self.assertEqual((s["enabled"], s["mode"], s["baud"], s["parity"], s["unit"], len(s["pins"])), (True, "basket", 4800, "even", "g", 1))

    def test_bad_values_are_refused_and_nothing_is_saved(self):
        for body in ({"mode": "fast"}, {"baud": 1234}, {"enabled": "yes"}, {"pins": ["not-an-id"]}, {"noise_g": -1}, {"poll_ms": 5}, {"pattern": "[0-9]+"}):
            r = self.patch(body)
            self.assertEqual(r.status_code, 400, body)
        self.assertEqual(self.client.get("/api/scales/settings/").json()["mode"], "both")

    def test_custom_type_needs_a_pattern(self):
        self.assertEqual(self.patch({"profile": "custom"}).json()["code"], "NEED_PATTERN")
        r = self.patch({"profile": "custom", "pattern": r"(?<weight>[0-9.]+)\s*kg"})
        self.assertEqual(r.status_code, 200, r.content)

    def test_too_many_pins(self):
        self.assertEqual(self.patch({"pins": [str(uuid.uuid4()) for _ in range(13)]}).status_code, 400)

    def test_locked_plan(self):
        with override_settings(SCALES_FEATURE_CHECK="dsp_scales.tests.test_api.deny"):
            r = self.patch({"enabled": True})
            self.assertEqual((r.status_code, r.json()["code"]), (403, "FEATURE_LOCKED"))
            self.assertFalse(self.client.get("/api/scales/settings/").json()["enabled"])


def deny(key):
    return False
