import json

from django.test import TestCase, override_settings


@override_settings(ROOT_URLCONF="dsp_scales.tests.urls", SCALES_AUDIT_SINK="")
class HelperTests(TestCase):
    def token(self):
        return self.client.post("/api/scales/helper-token/").json()["token"]

    def push(self, token, lines, port="COM3"):
        return self.client.post("/api/scales/live/", data=json.dumps({"lines": lines, "port": port}), content_type="application/json", HTTP_X_SCALE_TOKEN=token)

    def live(self, after=0):
        return self.client.get(f"/api/scales/live/?after={after}").json()

    def test_nothing_before_the_helper_speaks(self):
        self.assertEqual(self.live(), {"seq": 0, "lines": [], "age_ms": None, "port": ""})

    def test_token_is_made_once_and_stored_as_a_hash(self):
        t = self.token()
        self.assertGreater(len(t), 20)
        from dsp_scales.django_app.models import Setting
        self.assertNotIn(t, Setting.objects.get(key="helper_hash").value)
        self.assertTrue(self.client.get("/api/scales/settings/").json()["helper_ready"])

    def test_helper_pushes_and_screens_collect_only_new_lines(self):
        t = self.token()
        self.assertEqual(self.push(t, ["ST,GS,  1.000 kg", "ST,GS,  1.250 kg"]).json(), {"ok": True, "kept": 2})
        a = self.live()
        self.assertEqual([l["text"] for l in a["lines"]], ["ST,GS,  1.000 kg", "ST,GS,  1.250 kg"])
        self.assertEqual((a["seq"], a["port"]), (2, "COM3"))
        self.assertLess(a["age_ms"], 5000)
        self.push(t, ["ST,GS,  2.000 kg"])
        self.assertEqual([l["text"] for l in self.live(after=2)["lines"]], ["ST,GS,  2.000 kg"])
        self.assertEqual(self.live(after=3)["lines"], [])

    def test_only_the_latest_lines_are_kept(self):
        t = self.token()
        for i in range(4):
            self.push(t, [f"ST,GS,  {i}.000 kg"] * 20)
        self.assertEqual(len(self.live()["lines"]), 30)
        self.assertEqual(self.live()["seq"], 80)

    def test_wrong_or_missing_token_is_refused(self):
        self.token()
        for tok in ("nope", ""):
            r = self.push(tok, ["x"])
            self.assertEqual((r.status_code, r.json()["code"]), (401, "BAD_TOKEN"))
        self.assertEqual(self.live()["seq"], 0)

    def test_a_new_token_replaces_the_old_one(self):
        old = self.token()
        new = self.token()
        self.assertEqual(self.push(old, ["x"]).status_code, 401)
        self.assertEqual(self.push(new, ["ST,GS,  1.000 kg"]).status_code, 200)

    def test_junk_lines_are_dropped(self):
        t = self.token()
        r = self.push(t, ["", "  ", 5, None, "ST,GS,  1.000 kg\x00" + "x" * 500])
        self.assertEqual(r.json()["kept"], 1)
        self.assertEqual(len(self.live()["lines"][0]["text"]), 120)
        self.assertEqual(self.push(t, "not a list").status_code, 400)

    def test_helper_reads_the_port_settings(self):
        t = self.token()
        self.client.patch("/api/scales/settings/", data=json.dumps({"baud": 4800, "parity": "even", "poll_command": "W\\r\\n"}), content_type="application/json")
        r = self.client.get("/api/scales/helper-config/", HTTP_X_SCALE_TOKEN=t).json()
        self.assertEqual((r["baud"], r["parity"], r["poll_command"], r["data_bits"]), (4800, "even", "W\\r\\n", 8))
        self.assertEqual(self.client.get("/api/scales/helper-config/").status_code, 401)

    def test_connection_helper_can_be_chosen(self):
        self.assertEqual(self.client.patch("/api/scales/settings/", data=json.dumps({"connection": "helper"}), content_type="application/json").status_code, 200)

    def test_locked_plan_blocks_the_helper(self):
        t = self.token()
        with override_settings(SCALES_FEATURE_CHECK="dsp_scales.tests.test_api.deny"):
            self.assertEqual(self.push(t, ["x"]).status_code, 403)
            self.assertEqual(self.client.post("/api/scales/helper-token/").status_code, 403)
