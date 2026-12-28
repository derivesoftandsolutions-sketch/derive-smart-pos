import json
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from dsp_console.django_app import service as console
from dsp_console.django_app import signing
from dsp_licence.core import clean_key, due_for_sync, evaluate
from dsp_licence.django_app import service
from dsp_licence.django_app.models import Notice, State

T = date(2026, 6, 15)
KEY = str(Path(tempfile.mkdtemp()) / "k.key")


class CoreTests(SimpleTestCase):
    def pl(self, **kw):
        return {"status": "active", "valid_until": (T + timedelta(days=30)).isoformat(), "grace_days": 7, "features": ["gst"], **kw}

    def test_modes(self):
        self.assertEqual(evaluate(None, T)["mode"], "none")
        self.assertEqual(evaluate(self.pl(), T), {"mode": "active", "features": ["gst"], "valid_until": "2026-07-15", "grace_until": "2026-07-22", "days_left": 30})
        self.assertEqual(evaluate(self.pl(), T + timedelta(days=33))["mode"], "grace")
        self.assertEqual(evaluate(self.pl(), T + timedelta(days=33))["features"], ["gst"])
        e = evaluate(self.pl(), T + timedelta(days=38))
        self.assertEqual((e["mode"], e["features"]), ("expired", []))
        self.assertEqual(evaluate(self.pl(status="suspended"), T)["mode"], "suspended")
        self.assertEqual(evaluate(self.pl(status="none", valid_until=""), T)["mode"], "unplanned")

    def test_key_and_due(self):
        self.assertEqual(clean_key("dsp 7kq2 m9xa 3btd"), "DSP-7KQ2-M9XA-3BTD")
        self.assertEqual(clean_key("DSP-0000-0000-0000"), "")
        now = timezone.now()
        self.assertTrue(due_for_sync(None, now))
        self.assertFalse(due_for_sync(now - timedelta(hours=1), now))
        self.assertTrue(due_for_sync(now - timedelta(hours=7), now))


@override_settings(ROOT_URLCONF="dsp_licence.tests.urls", MIDDLEWARE=["dsp_messages.tests.mw.TestUser"], CONSOLE_AUDIT_SINK="", LICENCE_AUDIT_SINK="", CONSOLE_KEY_FILE=KEY,
                   LICENCE_CONTROL_URL="https://control.test", LICENCE_REQUIRED=False, LICENCE_STATS="")
class LicenceCase(TestCase):
    def setUp(self):
        cache.clear()
        from dsp_accounts.django_app import service as accounts
        self.owner = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        self.h = {"HTTP_X_TEST_USER": str(self.owner.id)}
        self.pub = signing.public_key()
        self.override = override_settings(LICENCE_PUBLIC_KEY=self.pub)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(cache.clear)
        console.list_plans()
        self.shop = console.create_shop(None, {"name": "Sri Oil", "owner_name": "Ravi"})
        self.server_calls = []

        def fake_call(url, body):
            self.server_calls.append(body)
            try:
                return {"ok": True, **console.sync(body, "1.2.3.4")}
            except console.ConsoleError as exc:        # what the HTTP layer would turn into an error answer
                raise service.LicenceError(exc.code, exc.message, exc.status) from None
        p = mock.patch.object(service, "_call", fake_call)
        p.start()
        self.addCleanup(p.stop)

    def post(self, path, body=None):
        return self.client.post(path, data=json.dumps(body or {}), content_type="application/json", **self.h)

    def sub(self, plan="standard", months=12, **kw):
        console.subscribe(None, self.shop.pk, {"plan": plan, "months": months, **kw})

    def test_no_licence_keeps_everything_unless_required(self):
        self.assertTrue(service.allowed("gst"))
        self.assertEqual(self.client.get("/api/licence/status/", **self.h).json()["mode"], "none")
        with override_settings(LICENCE_REQUIRED=True):
            cache.clear()
            self.assertFalse(service.allowed("gst"))
            self.assertTrue(service.allowed("pos_scan"))

    def test_activate_then_features_follow_the_plan(self):
        self.sub("standard")
        r = self.post("/api/licence/activate/", {"key": self.shop.activation_key.lower()})
        self.assertEqual(r.status_code, 200, r.content)
        st = r.json()
        self.assertEqual((st["mode"], st["plan"], st["activated"], st["key_hint"]), ("active", "standard", True, self.shop.activation_key[-4:]))
        self.assertTrue(service.allowed("customers"))
        self.assertFalse(service.allowed("meetings"))
        self.assertTrue(service.allowed("pos_scan"))

    def test_bad_key_and_not_set_up(self):
        self.assertEqual(self.post("/api/licence/activate/", {"key": "nonsense"}).json()["code"], "BAD_KEY")
        r = self.post("/api/licence/activate/", {"key": "DSP-AAAA-BBBB-CCCC"})
        self.assertEqual((r.status_code, r.json()["code"]), (404, "BAD_KEY"))
        self.assertEqual(State.objects.get().activation_key, "")
        with override_settings(LICENCE_PUBLIC_KEY=""):
            self.assertEqual(self.post("/api/licence/activate/", {"key": self.shop.activation_key}).json()["code"], "NOT_SET_UP")

    def test_upgrade_arrives_on_next_sync(self):
        self.sub("basic")
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        self.assertFalse(service.allowed("gst"))
        self.sub("pro", when="now")
        self.assertEqual(self.post("/api/licence/sync/").json()["plan"], "pro")
        self.assertTrue(service.allowed("gst"))

    def test_expiry_grace_and_lock(self):
        self.sub("pro", months=1)
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        end = date.fromisoformat(service.status()["valid_until"])
        for offset, mode, gst in ((0, "active", True), (3, "grace", True), (9, "expired", False)):
            cache.clear()
            with mock.patch("django.utils.timezone.localdate", return_value=end + timedelta(days=offset)):
                st = service.status()
                self.assertEqual((st["mode"], service.allowed("gst")), (mode, gst), offset)

    def test_suspended_locks_everything_paid(self):
        self.sub("pro")
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        console.set_suspended(None, self.shop.pk, True)
        st = self.post("/api/licence/sync/").json()
        self.assertEqual(st["mode"], "suspended")
        self.assertFalse(service.allowed("customers"))

    def test_tampered_or_copied_licence_is_not_trusted(self):
        self.sub("pro")
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        s = State.objects.get()
        p = json.loads(s.payload)
        p["features"] = list(p["features"]) + ["everything"]
        s.payload = json.dumps(p, sort_keys=True)
        s.save()
        cache.clear()
        st = service.status()
        self.assertEqual((st["mode"], st["features"]), ("invalid", []))
        self.assertFalse(service.allowed("gst"))
        s.payload = ""
        s.install_id = "other-computer"                 # the same file on another computer
        s.save()
        self.post("/api/licence/sync/")                 # the server has this key tied to the first computer
        self.assertEqual(service.status()["last_error"], "This key is already used on another computer. Ask Derive support to move it.")

    def test_offline_keeps_the_last_licence(self):
        self.sub("pro")
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        with mock.patch.object(service, "_call", side_effect=service.LicenceError("OFFLINE", "Could not reach the licence server. The last licence keeps working.", 503)):
            r = self.post("/api/licence/sync/")
            self.assertEqual((r.status_code, r.json()["code"]), (503, "OFFLINE"))
            self.assertEqual(service.tick()["mode"], "active")     # tick never raises
        self.assertTrue(service.allowed("gst"))
        self.assertTrue(service.status()["last_error"])

    def test_tick_only_syncs_when_due(self):
        self.sub("pro")
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        n = len(self.server_calls)
        self.client.post("/api/licence/tick/", **self.h)
        self.assertEqual(len(self.server_calls), n)
        State.objects.update(last_try_at=timezone.now() - timedelta(hours=7))
        self.client.post("/api/licence/tick/", **self.h)
        self.assertEqual(len(self.server_calls), n + 1)

    def test_messages_arrive_are_read_and_reported(self):
        self.sub("pro")
        console.create_notice(None, {"title": "Renew soon", "body": "Please renew.", "kind": "renewal"})
        self.post("/api/licence/activate/", {"key": self.shop.activation_key})
        got = self.client.get("/api/licence/notices/", **self.h).json()["notices"]
        self.assertEqual([(n["title"], n["read"]) for n in got], [("Renew soon", False)])
        self.assertEqual(service.status()["unread"], 1)
        self.assertEqual(self.post(f"/api/licence/notices/{got[0]['id']}/read/").status_code, 200)
        self.assertEqual(service.status()["unread"], 0)
        self.post("/api/licence/sync/")
        self.assertEqual(self.server_calls[-1]["read"], [Notice.objects.get().remote_id])
        row = console.list_notices()[0]
        self.assertEqual((row["delivered"], row["read"]), (1, 1))
        console.end_notice(None, row["id"])
        self.post("/api/licence/sync/")
        self.assertEqual(self.client.get("/api/licence/notices/", **self.h).json()["notices"], [])

    def test_only_the_owner_may_activate_through_the_real_rules(self):
        from config.auth_rules import ROUTES
        rules = {(p, m): need for p, m, need in ROUTES}
        self.assertEqual(rules[("/api/licence/activate", "POST")], "settings.manage")
        self.assertEqual(rules[("/api/console/sync", "POST")], "@public")
        self.assertEqual(rules[("/api/console", "*")], "console.manage")
