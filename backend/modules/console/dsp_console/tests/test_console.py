import base64
import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from dsp_console.core import add_months, canonical, clean_features, clean_key, new_key, period_end, shop_state
from dsp_console.django_app.models import Notice, Shop

KEYDIR = tempfile.mkdtemp()


class CoreTests(SimpleTestCase):
    def test_states(self):
        t = date(2026, 6, 15)
        st = lambda end, susp=False: shop_state(end, t, 7, susp)
        self.assertEqual(st(None), "new")
        self.assertEqual(st(t + timedelta(days=60)), "active")
        self.assertEqual(st(t + timedelta(days=14)), "expiring")
        self.assertEqual(st(t), "expiring")
        self.assertEqual(st(t - timedelta(days=1)), "grace")
        self.assertEqual(st(t - timedelta(days=7)), "grace")
        self.assertEqual(st(t - timedelta(days=8)), "expired")
        self.assertEqual(st(t + timedelta(days=90), True), "suspended")

    def test_dates(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(period_end(date(2026, 1, 1), 12), date(2026, 12, 31))
        self.assertEqual(period_end(date(2026, 3, 15), 1), date(2026, 4, 14))

    def test_keys_and_features(self):
        k = new_key(lambda a: a[3])
        self.assertEqual(clean_key(k.lower().replace("-", " ")), k)
        self.assertEqual(clean_key("DSP-AAAA-BBBB-0000"), "")
        self.assertEqual(clean_features(["gst", "bogus", "customers", "gst"]), ["customers", "gst"])
        self.assertEqual(canonical({"b": 1, "a": "x"}), b'{"a":"x","b":1}')


@override_settings(ROOT_URLCONF="dsp_console.tests.urls", MIDDLEWARE=["dsp_messages.tests.mw.TestUser"], CONSOLE_AUDIT_SINK="", CONSOLE_KEY_FILE=str(Path(KEYDIR) / "k.key"))
class ConsoleCase(TestCase):
    def setUp(self):
        cache.clear()
        from dsp_accounts.django_app import service as accounts
        self.dev = accounts.create_owner("owner@derive.test", "Developer", "owner-password-1")

    def call(self, method, path, body=None, user=True):
        h = {"HTTP_X_TEST_USER": str(self.dev.id)} if user else {}
        if method == "get":
            return self.client.get(path, **h)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json", **h)

    def plans(self):
        return {p["code"]: p for p in self.call("get", "/api/console/plans/").json()["plans"]}

    def shop(self, name="Sri Oil Store", **kw):
        r = self.call("post", "/api/console/shops/", {"name": name, "owner_name": "Ravi", **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["shop"]

    def subscribe(self, shop, plan="pro", **kw):
        r = self.call("post", f"/api/console/shops/{shop['id']}/subscribe/", {"plan": plan, **kw})
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()["shop"]

    def sync(self, shop, install="inst-1", **kw):
        return self.client.post("/api/console/sync/", data=json.dumps({"key": shop["activation_key"], "install_id": install, **kw}), content_type="application/json")

    def verify(self, lic):
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(self.call("get", "/api/console/settings/").json()["public_key"]))
        pub.verify(base64.b64decode(lic["signature"]), canonical(lic["payload"]))      # raises if wrong

    def test_starter_plans_and_edit(self):
        p = self.plans()
        self.assertEqual(set(p), {"basic", "standard", "pro"})
        self.assertEqual(p["basic"]["features"], [])
        self.assertIn("meetings", p["pro"]["features"])
        r = self.call("patch", f"/api/console/plans/{p['standard']['id']}/", {"price_paise": 499900, "months": 12, "features": ["gst", "customers", "nope"]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.plans()["standard"]["price_paise"], 499900)
        self.assertEqual(self.plans()["standard"]["features"], ["customers", "gst"])
        self.assertEqual(self.call("patch", f"/api/console/plans/{p['basic']['id']}/", {"price_paise": -5}).json()["code"], "BAD_PRICE")

    def test_shop_lifecycle_and_state(self):
        self.plans()
        s = self.shop()
        self.assertEqual((s["state"], s["plan"]), ("new", ""))
        self.assertRegex(s["activation_key"], r"^DSP-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$")
        s = self.subscribe(s, "pro", months=12, amount_paise=999900, method="upi", reference="UTR123")
        self.assertEqual((s["state"], s["plan"], s["paid_paise"]), ("active", "Pro", 999900))
        self.assertEqual(s["days_left"], (date.fromisoformat(s["ends_on"]) - timezone.localdate()).days)

    def test_renewal_extends_and_plan_change_now_replaces(self):
        self.plans()
        s = self.subscribe(self.shop(), "standard", months=1)
        first_end = s["ends_on"]
        s = self.subscribe(s, "standard", months=1)                       # renewal starts after the current month
        self.assertGreater(s["ends_on"], first_end)
        self.assertEqual(len(self.call("get", f"/api/console/shops/{s['id']}/").json()["shop"]["subscriptions"]), 2)
        s = self.subscribe(s, "pro", when="now", months=12)               # upgrade today
        self.assertEqual(s["plan"], "Pro")
        self.assertEqual(s["starts_on"], timezone.localdate().isoformat())

    def test_suspend_and_cancel(self):
        self.plans()
        s = self.subscribe(self.shop(), "pro")
        self.assertEqual(self.call("post", f"/api/console/shops/{s['id']}/suspend/").json()["shop"]["state"], "suspended")
        self.assertEqual(self.call("post", f"/api/console/shops/{s['id']}/resume/").json()["shop"]["state"], "active")
        sid = self.call("get", f"/api/console/shops/{s['id']}/").json()["shop"]["subscriptions"][0]["id"]
        self.assertEqual(self.call("post", f"/api/console/shops/{s['id']}/subscriptions/{sid}/cancel/").json()["shop"]["state"], "new")

    def test_validation(self):
        self.plans()
        self.assertEqual(self.call("post", "/api/console/shops/", {"name": ""}).json()["code"], "MISSING")
        s = self.shop()
        sub = lambda b: self.call("post", f"/api/console/shops/{s['id']}/subscribe/", b).json().get("code")
        self.assertEqual(sub({"plan": "nope"}), "BAD_PLAN")
        self.assertEqual(sub({"plan": "pro", "months": 0}), "BAD_MONTHS")
        self.assertEqual(sub({"plan": "pro", "starts_on": "2026-05-01", "ends_on": "2026-04-01"}), "BAD_DATE")
        self.assertEqual(sub({"plan": "pro", "amount_paise": -1}), "BAD_AMOUNT")
        self.assertEqual(sub({"plan": "pro", "amount_paise": 100, "method": "gold"}), "BAD_METHOD")

    def test_sync_gives_a_signed_licence_bound_to_one_computer(self):
        self.plans()
        s = self.subscribe(self.shop(), "standard", months=12)
        r = self.sync(s, version="1.0", stats={"bills_30d": 120, "users": 3})
        self.assertEqual(r.status_code, 200, r.content)
        lic = r.json()["licence"]
        self.verify(lic)
        p = lic["payload"]
        self.assertEqual((p["plan"], p["status"], p["install_id"], p["shop_id"]), ("standard", "active", "inst-1", s["id"]))
        self.assertIn("customers", p["features"])
        self.assertNotIn("meetings", p["features"])
        self.assertEqual(p["valid_until"], s["ends_on"])
        again = self.sync(s, install="inst-2")                           # another computer with the same key
        self.assertEqual((again.status_code, again.json()["code"]), (409, "IN_USE"))
        self.call("post", f"/api/console/shops/{s['id']}/unbind/")
        self.assertEqual(self.sync(s, install="inst-2").status_code, 200)
        d = self.call("get", f"/api/console/shops/{s['id']}/").json()["shop"]
        self.assertEqual((d["bound"], d["app_version"], d["stats"]["bills_30d"]), (True, "", 120))

    def test_suspended_licence_has_no_features(self):
        self.plans()
        s = self.subscribe(self.shop(), "pro")
        self.call("post", f"/api/console/shops/{s['id']}/suspend/")
        p = self.sync(s).json()["licence"]["payload"]
        self.assertEqual((p["status"], p["features"]), ("suspended", []))

    def test_unknown_key_and_throttle(self):
        r = self.client.post("/api/console/sync/", data=json.dumps({"key": "DSP-AAAA-BBBB-CCCC", "install_id": "x"}), content_type="application/json")
        self.assertEqual((r.status_code, r.json()["code"]), (404, "BAD_KEY"))
        for _ in range(8):
            r = self.client.post("/api/console/sync/", data=json.dumps({"key": "nonsense", "install_id": "x"}), content_type="application/json")
        self.assertEqual(r.status_code, 429)

    def test_extra_features_on_top_of_plan(self):
        self.plans()
        s = self.subscribe(self.shop(), "basic", extra_features=["gst"])
        self.assertEqual(self.sync(s).json()["licence"]["payload"]["features"], ["gst"])

    def test_notices_to_everyone_plan_state_and_chosen_shops(self):
        self.plans()
        a = self.subscribe(self.shop("A"), "pro")
        b = self.subscribe(self.shop("B"), "basic")
        n = lambda b: self.call("post", "/api/console/notices/", {"title": "Hi", "body": "Hello", **b})
        self.assertEqual(n({"audience": "all"}).status_code, 201)
        self.assertEqual(n({"audience": "plan", "plan": "pro"}).status_code, 201)
        self.assertEqual(n({"audience": "shops", "shop_ids": [b["id"]]}).status_code, 201)
        self.assertEqual(n({"audience": "state", "state": "expired"}).status_code, 201)
        self.assertEqual(n({"audience": "shops", "shop_ids": []}).json()["code"], "NO_ONE")
        self.assertEqual(n({"audience": "plan", "plan": "zzz"}).json()["code"], "BAD_PLAN")
        got_a = self.sync(a).json()["notices"]
        got_b = self.sync(b).json()["notices"]
        self.assertEqual(len(got_a), 2)     # all + pro
        self.assertEqual(len(got_b), 2)     # all + chosen
        ids = [x["id"] for x in got_a]
        self.sync(a, read=ids[:1])
        rows = {x["title"] + str(x["id"]): x for x in self.call("get", "/api/console/notices/").json()["notices"]}
        first = next(x for x in rows.values() if x["audience"] == "all")
        self.assertEqual((first["targets"], first["delivered"], first["read"]), (2, 2, 1 if first["id"] in ids[:1] else 0))

    def test_ended_and_expired_notices_stop(self):
        self.plans()
        a = self.subscribe(self.shop("A"), "pro")
        nid = self.call("post", "/api/console/notices/", {"title": "T", "body": "B"}).json()["notices"][0]["id"]
        self.call("post", "/api/console/notices/", {"title": "Old", "body": "B", "expires_on": (date.today() - timedelta(days=1)).isoformat()})
        self.assertEqual([x["title"] for x in self.sync(a).json()["notices"]], ["T"])
        self.call("post", f"/api/console/notices/{nid}/end/")
        self.assertEqual(self.sync(a).json()["notices"], [])

    def test_suggested_message(self):
        self.plans()
        s = self.shop()
        self.assertEqual(self.call("get", f"/api/console/shops/{s['id']}/suggest/").json()["kind"], "info")
        s = self.subscribe(s, "pro", months=1)
        t = self.call("get", f"/api/console/shops/{s['id']}/suggest/").json()
        self.assertIn(s["ends_on"], t["body"])
        self.assertEqual(t["kind"], "renewal")

    def test_stats(self):
        self.plans()
        a = self.subscribe(self.shop("A"), "pro", months=12, amount_paise=500000)
        b = self.subscribe(self.shop("B"), "standard", months=1, amount_paise=100000)
        self.shop("C")
        self.sync(a, stats={"bills_30d": 50})
        st = self.call("get", "/api/console/stats/").json()
        self.assertEqual(st["shops"], 3)
        self.assertEqual(st["paying"], 2)
        self.assertEqual(st["by_state"]["new"], 1)
        self.assertEqual(st["revenue"]["all_paise"], 600000)
        self.assertEqual(st["revenue"]["month_paise"], 600000)
        self.assertEqual(st["never_connected"], 2)
        self.assertEqual(st["busiest"][0]["name"], "A")
        self.assertEqual({p["plan"]: p["shops"] for p in st["plans"]}, {"Pro": 1, "Standard": 1})
        self.assertEqual(len(st["months"]), 6)
        self.assertEqual(st["expiring_30"], 1)

    def test_search_filter_archive(self):
        self.plans()
        self.shop("Madurai Seeds", city="Madurai")
        self.shop("Trichy Oil", city="Trichy")
        names = lambda q: [s["name"] for s in self.call("get", f"/api/console/shops/?{q}").json()["shops"]]
        self.assertEqual(names("q=trichy"), ["Trichy Oil"])
        self.assertEqual(names("state=new"), ["Trichy Oil", "Madurai Seeds"])
        sid = Shop.objects.get(name="Trichy Oil").pk
        self.call("patch", f"/api/console/shops/{sid}/", {"archived": True})
        self.assertEqual(names("q="), ["Madurai Seeds"])
        self.assertEqual(names("archived=1"), ["Trichy Oil"])
