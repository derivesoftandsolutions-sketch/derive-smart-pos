import json
from datetime import timedelta

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from dsp_accounts.django_app import service as accounts
from dsp_accounts.django_app.models import User
from dsp_audit.django_app.models import AuditEntry
from dsp_counters.django_app.models import Counter

MIDDLEWARE = ["dsp_counters.tests.mw.TestUser"]


@override_settings(ROOT_URLCONF="dsp_counters.tests.urls", MIDDLEWARE=MIDDLEWARE, COUNTERS_AUDIT_SINK="dsp_audit.django_app.sink.record", COUNTERS_MAX=2,
                   ACCOUNTS_LOGIN_GATE="config.gates.login_gate")
class CountersCase(TestCase):
    def setUp(self):
        self.owner = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        self.sam = accounts.create_user(self.owner, email="sam@shop.test", display_name="Sam", role="cashier", password="sam-password-1")

    def call(self, method, path, body=None, client=None, user=None):
        c = client or self.client
        extra = {"HTTP_X_TEST_USER": str(user.id)} if user else {}
        if method == "get":
            return c.get("/api/counters/" + path, **extra)
        return getattr(c, method)("/api/counters/" + path, data=json.dumps(body or {}), content_type="application/json", **extra)

    def make(self, **kw):
        r = self.call("post", "", {"name": "Counter 1", **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def phone(self, token, ua="Mozilla/5.0 (iPhone; CPU iPhone OS 17) Safari/605"):
        phone = Client(HTTP_USER_AGENT=ua)
        return phone, self.call("post", "claim/", {"token": token}, client=phone)


class LinkTests(CountersCase):
    def test_create_limit_rename_and_remove(self):
        a = self.make()
        self.assertEqual((a["counter"]["number"], a["counter"]["status"], a["counter"]["link_open"]), (1, "not_connected", True))
        self.assertEqual(self.call("post", "", {"name": "counter 1"}).status_code, 409)          # same name
        self.make(name="Counter 2")
        r = self.call("post", "", {"name": "Counter 3"})
        self.assertEqual((r.status_code, r.json()["code"]), (402, "PLAN_LIMIT"))
        cid = a["counter"]["id"]
        self.assertEqual(self.call("patch", f"{cid}/", {"name": "Front desk", "daily": True}).json()["counter"]["name"], "Front desk")
        self.call("patch", f"{cid}/", {"is_active": False})
        self.assertEqual(self.make(name="Counter 3")["counter"]["number"], 3)     # a switched-off counter frees a place
        self.assertEqual(self.call("patch", f"{cid}/", {"is_active": True}).status_code, 402)          # ... and cannot be switched back on over the limit
        self.assertEqual(self.call("delete", f"{cid}/").status_code, 200)
        self.assertEqual(len(self.call("get", "").json()["counters"]), 2)

    def test_token_is_stored_only_as_a_hash(self):
        token = self.make()["token"]
        self.assertNotIn(token, Counter.objects.get().link_hash)
        self.assertEqual(len(Counter.objects.get().link_hash), 64)

    def test_device_pairs_once_and_a_second_device_is_refused(self):
        made = self.make()
        phone, r = self.phone(made["token"])
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("dsp_device", r.cookies)
        self.assertTrue(r.cookies["dsp_device"]["httponly"])
        self.assertEqual(self.call("get", "device/", client=phone).json()["counter"]["name"], "Counter 1")
        # the same phone opening the link again is fine
        self.assertEqual(self.call("post", "claim/", {"token": made["token"]}, client=phone).status_code, 200)
        # another phone with the forwarded link is not
        other, r2 = self.phone(made["token"], "Mozilla/5.0 (Windows NT 10.0) Chrome/120 Safari/537")
        self.assertEqual((r2.status_code, r2.json()["code"]), (409, "LINK_USED"))
        self.assertEqual(self.call("get", "device/", client=other).json()["counter"], None)
        row = self.call("get", "").json()["counters"][0]
        self.assertEqual((row["device"], row["status"]), ("iPhone · Safari", "online"))
        self.assertTrue(AuditEntry.objects.filter(action="counter.paired").exists())
        self.assertTrue(AuditEntry.objects.filter(action="counter.claim_refused").exists())

    def test_wrong_and_expired_links(self):
        self.assertEqual(self.phone("x" * 43)[1].status_code, 404)
        self.assertEqual(self.phone("short")[1].status_code, 404)
        made = self.make()
        Counter.objects.update(link_expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.phone(made["token"])[1].json()["code"], "LINK_EXPIRED")

    def test_new_link_and_unpair_cut_the_old_device_off(self):
        made = self.make()
        phone, _ = self.phone(made["token"])
        cid = made["counter"]["id"]
        fresh = self.call("post", f"{cid}/link/").json()["token"]
        self.assertNotEqual(fresh, made["token"])
        self.assertIsNone(self.call("get", "device/", client=phone).json()["counter"])               # the old device is no longer a counter
        self.assertEqual(self.phone(made["token"])[1].status_code, 404)                              # the old link is dead
        tablet, r = self.phone(fresh)
        self.assertEqual(r.status_code, 200)
        self.call("post", f"{cid}/unpair/")
        self.assertIsNone(self.call("get", "device/", client=tablet).json()["counter"])

    def test_pairing_ends_at_midnight_unless_daily(self):
        made = self.make()
        phone, _ = self.phone(made["token"])
        self.assertIsNotNone(Counter.objects.get().paired_until)
        Counter.objects.update(paired_until=timezone.now() - timedelta(minutes=1))
        d = self.call("get", "device/", client=phone).json()
        self.assertEqual((d["counter"], d["why"]), (None, "expired"))
        self.call("patch", f"{made['counter']['id']}/", {"daily": True})      # daily use: no end
        self.assertIsNone(Counter.objects.get().paired_until)
        self.assertEqual(self.call("get", "device/", client=phone).json()["counter"]["name"], "Counter 1")


class SignInTests(CountersCase):
    def login(self, client, **kw):
        return client.post("/api/accounts/login/", data=json.dumps({"email": "sam@shop.test", "password": "sam-password-1", **kw}), content_type="application/json")

    def test_cashier_needs_a_connected_counter_only_when_required(self):
        laptop = Client()
        self.assertEqual(self.login(laptop).status_code, 200)                    # off by default: signs in anywhere
        self.call("patch", "settings/", {"require_link": True})
        r = self.login(Client())
        self.assertEqual((r.status_code, r.json()["code"]), (403, "DEVICE_NOT_ALLOWED"))
        made = self.make()
        phone, _ = self.phone(made["token"])
        self.assertEqual(self.login(phone).status_code, 200)
        # the owner is never blocked
        r = Client().post("/api/accounts/login/", data=json.dumps({"email": "owner@shop.test", "password": "owner-password-1"}), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        # a wrong password still says wrong password, not the device message
        self.assertEqual(self.login(Client(), password="nope").json()["code"], "INVALID_CREDENTIALS")

    def test_switched_off_counter_does_not_let_the_cashier_in(self):
        self.call("patch", "settings/", {"require_link": True})
        made = self.make()
        phone, _ = self.phone(made["token"])
        self.call("patch", f"{made['counter']['id']}/", {"is_active": False})
        self.assertEqual(self.login(phone).status_code, 403)


class LiveTests(CountersCase):
    def test_heartbeat_shows_who_is_on_the_counter_and_sign_off_clears_it(self):
        made = self.make()
        phone, _ = self.phone(made["token"])
        self.assertEqual(self.call("post", "heartbeat/", client=phone, user=self.sam).json()["counter"]["name"], "Counter 1")
        row = self.call("get", "").json()["counters"][0]
        self.assertEqual((row["status"], row["cashier"]), ("online", "Sam"))
        Counter.objects.update(last_seen_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.call("get", "").json()["counters"][0]["status"], "offline")
        self.call("post", "heartbeat/", client=phone, user=self.sam)
        self.call("post", "sign-off/", client=phone, user=self.sam)
        self.assertEqual(self.call("get", "").json()["counters"][0]["cashier"], "")
        # a computer that is not a counter just gets counter: null
        self.assertIsNone(self.call("post", "heartbeat/", client=Client(), user=self.sam).json()["counter"])

    def test_settings_and_addresses(self):
        d = self.call("get", "").json()
        self.assertIn("addresses", d)
        self.assertEqual((d["settings"]["limit"], d["settings"]["used"]), (2, 0))
        s = self.call("patch", "settings/", {"base_url": "http://192.168.1.20:3010/", "require_link": True}).json()["settings"]
        self.assertEqual((s["base_url"], s["require_link"]), ("http://192.168.1.20:3010", True))
        self.assertEqual(self.call("patch", "settings/", {"base_url": "nonsense"}).status_code, 400)
        self.assertEqual(self.call("patch", "settings/", {"require_link": "yes"}).status_code, 400)
        self.assertEqual(self.call("patch", "settings/", {"colour": "red"}).status_code, 400)


class AddressTests(CountersCase):
    def test_the_address_a_link_was_made_with_is_kept(self):
        made = self.make(base="http://192.168.1.20:3010")
        self.assertEqual(made["counter"]["link_base"], "http://192.168.1.20:3010")
        cid = made["counter"]["id"]
        self.assertEqual(self.call("post", f"{cid}/link/", {"base": "http://derivepos.local:3010"}).json()["counter"]["link_base"], "http://derivepos.local:3010")
        self.assertEqual(self.call("post", f"{cid}/link/", {"base": "javascript:alert(1)"}).status_code, 400)
        self.assertEqual(self.call("post", f"{cid}/link/").json()["counter"]["link_base"], "")       # an older client sends none: nothing to compare

    def test_name_setting(self):
        s = self.call("get", "settings/").json()["settings"]
        self.assertEqual((s["use_name"], s["host_name"]), (False, "derivepos"))
        s = self.call("patch", "settings/", {"use_name": True, "host_name": " My-Shop "}).json()["settings"]
        self.assertEqual((s["use_name"], s["host_name"]), (True, "my-shop"))
        for bad in ("a", "has space", "-bad", "bad-", "x" * 31, "shop.local", ""):
            self.assertEqual(self.call("patch", "settings/", {"host_name": bad}).status_code, 400, bad)
        self.assertEqual(self.call("patch", "settings/", {"use_name": "yes"}).status_code, 400)
        self.assertIn("name_service", s)


class FakeZeroconf:
    created = 0

    def __init__(self):
        FakeZeroconf.created += 1
        self.registered, self.unregistered = [], []

    def register_service(self, info):
        self.registered.append(info)

    def unregister_service(self, info):
        self.unregistered.append(info)


class FakeInfo:
    def __init__(self, type_, name, addresses, port, server, properties=None):
        self.name, self.addresses, self.port, self.server = name, addresses, port, server


class NameAnnouncementTests(TestCase):
    def setUp(self):
        from dsp_counters.django_app import mdns
        self.mdns = mdns
        mdns.apply(False, "", [], 3010)
        mdns._zc = None
        FakeZeroconf.created = 0
        self.f = (FakeZeroconf, FakeInfo)

    def test_announces_follows_the_network_and_stops(self):
        m = self.mdns
        m.apply(True, "derivepos", ["10.82.19.214"], 3010, self.f)
        self.assertEqual((m.status()["running"], m.status()["name"]), (True, "derivepos.local"))
        zc = m._zc
        self.assertEqual(zc.registered[0].server, "derivepos.local.")
        m.apply(True, "derivepos", ["10.82.19.214"], 3010, self.f)                 # nothing changed: nothing done
        self.assertEqual(len(zc.registered), 1)
        m.apply(True, "derivepos", ["192.168.43.7"], 3010, self.f)                 # a new network: same name, new address
        self.assertEqual((len(zc.registered), len(zc.unregistered)), (2, 1))
        self.assertEqual(zc.registered[1].addresses, [bytes([192, 168, 43, 7])])
        m.apply(False, "derivepos", ["192.168.43.7"], 3010, self.f)
        self.assertFalse(m.status()["running"])
        self.assertEqual(len(zc.unregistered), 2)

    def test_no_address_or_no_package_is_explained_not_raised(self):
        m = self.mdns
        m.apply(True, "derivepos", [], 3010, self.f)
        self.assertIn("No network address", m.status()["error"])
        def broken(*a, **k):
            raise OSError("no multicast")
        m.apply(True, "derivepos", ["10.0.0.5"], 3010, (broken, FakeInfo))
        self.assertIn("Could not start", m.status()["error"])
        self.assertFalse(m.status()["running"])


class ShowAgainAndWaiting(CountersCase):
    def test_unused_link_can_be_shown_again_until_a_device_uses_it(self):
        made = self.make()
        cid = made["counter"]["id"]
        again = self.call("get", f"{cid}/link/")
        self.assertEqual((again.status_code, again.json()["token"]), (200, made["token"]))
        phone, _ = self.phone(made["token"])
        gone = self.call("get", f"{cid}/link/")
        self.assertEqual((gone.status_code, gone.json()["code"]), (404, "NO_OPEN_LINK"))
        self.assertEqual(Counter.objects.get().link_token, "")                  # the secret is not kept once the link is used
        new = self.call("post", f"{cid}/link/", {}).json()["token"]
        self.assertEqual(self.call("get", f"{cid}/link/").json()["token"], new)
        Counter.objects.update(link_expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.call("get", f"{cid}/link/").status_code, 404)    # a link that ran out cannot be shown

    def test_connected_device_shows_online_waiting_for_a_cashier_not_offline(self):
        made = self.make()
        phone, _ = self.phone(made["token"])
        row = self.call("get", "").json()["counters"][0]
        self.assertEqual((row["status"], row["signed_in"], row["cashier"]), ("online", False, ""))
        Counter.objects.update(last_seen_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.call("get", "").json()["counters"][0]["status"], "offline")
        phone.get("/api/counters/device/")                                        # the phone's sign-in page asks who it is: that is a sign of life
        self.assertEqual(self.call("get", "").json()["counters"][0]["status"], "online")
        self.call("post", "heartbeat/", client=phone, user=self.sam)
        self.assertEqual(self.call("get", "").json()["counters"][0]["signed_in"], True)
