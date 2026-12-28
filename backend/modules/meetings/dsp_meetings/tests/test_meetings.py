import json

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings

from dsp_accounts.django_app import service as accounts
from dsp_meetings.core import check_code, clean_code, make_code, new_ref, split_code
from dsp_meetings.django_app.models import Signal
from dsp_messages.django_app.models import Message


class CoreTests(SimpleTestCase):
    def test_code_roundtrip_and_binding(self):
        c = make_code("k", "AB3D", "m1", "u1")
        self.assertEqual(len(c), 14)
        self.assertTrue(check_code("k", c, "m1", "u1"))
        self.assertTrue(check_code("k", c.lower().replace("-", " "), "m1", "u1"))
        self.assertFalse(check_code("k", c, "m1", "u2"))        # another person
        self.assertFalse(check_code("k", c, "m2", "u1"))        # another meeting
        self.assertFalse(check_code("other", c, "m1", "u1"))    # another server key
        self.assertFalse(check_code("k", "AB3D-XXXX-XXXX", "m1", "u1"))

    def test_clean_and_split(self):
        self.assertEqual(clean_code("ab3d-efgh-jkmn"), "AB3DEFGHJKMN")
        self.assertEqual(clean_code("AB3D-0000-0000"), "")      # 0 is not in the alphabet
        self.assertEqual(clean_code("short"), "")
        self.assertEqual(split_code("AB3DEFGHJKMN"), ("AB3D", "EFGHJKMN"))
        self.assertEqual(len(new_ref(lambda a: a[0])), 4)


@override_settings(ROOT_URLCONF="dsp_meetings.tests.urls", MIDDLEWARE=["dsp_messages.tests.mw.TestUser"], MEETINGS_AUDIT_SINK="", MEETINGS_FEATURE_CHECK="",
                   MEETINGS_PEOPLE="config.meetings_glue", MEETINGS_NOTIFY="config.meetings_glue", MESSAGES_PEOPLE="config.gates.chat_people")
class MeetingCase(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        self.tri = accounts.create_user(self.admin, email="tri@shop.test", display_name="Manager Trichy", role="manager", password="tri-password-1")
        self.mad = accounts.create_user(self.admin, email="mad@shop.test", display_name="Manager Madurai", role="manager", password="mad-password-1")
        self.cash = accounts.create_user(self.admin, email="c@shop.test", display_name="Cashier", role="cashier", password="cash-password-1")

    def call(self, user, method, path, body=None):
        h = {"HTTP_X_TEST_USER": str(user.id)}
        if method == "get":
            return self.client.get(path, **h)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json", **h)

    def on(self):
        self.assertEqual(self.call(self.admin, "patch", "/api/meetings/host/settings/", {"enabled": True}).status_code, 200)

    def start(self, people=None):
        self.on()
        people = people or [(self.tri, "Trichy"), (self.mad, "Madurai")]
        r = self.call(self.admin, "post", "/api/meetings/host/meetings/", {"title": "Weekly", "invitees": [{"user_id": str(u.id), "label": l} for u, l in people]})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["meeting"]

    def code_of(self, m, user):
        return next(i["code"] for i in m["invites"] if i["user_id"] == str(user.id))

    def join(self, user, code):
        return self.call(user, "post", "/api/meetings/join/", {"code": code})

    def test_off_by_default(self):
        self.assertFalse(self.call(self.admin, "get", "/api/meetings/settings/").json()["enabled"])
        r = self.call(self.admin, "post", "/api/meetings/host/meetings/", {"title": "x", "invitees": []})
        self.assertEqual(r.json()["code"], "MEETINGS_OFF")

    def test_people_are_managers_only(self):
        self.on()
        names = [p["name"] for p in self.call(self.admin, "get", "/api/meetings/host/people/").json()["people"]]
        self.assertEqual(names, ["Manager Madurai", "Manager Trichy"])

    def test_create_validates(self):
        self.on()
        post = lambda b: self.call(self.admin, "post", "/api/meetings/host/meetings/", b).json()["code"]
        self.assertEqual(post({"title": "", "invitees": [{"user_id": str(self.tri.id)}]}), "BAD_TITLE")
        self.assertEqual(post({"title": "Weekly", "invitees": []}), "NO_ONE")
        self.assertEqual(post({"title": "Weekly", "invitees": [{"user_id": str(self.cash.id)}]}), "BAD_PERSON")      # a cashier is not invitable
        self.assertEqual(post({"title": "Weekly", "invitees": [{"user_id": "nope"}]}), "BAD_PERSON")

    def test_each_manager_gets_a_different_code_in_the_message_window(self):
        m = self.start()
        a, b = self.code_of(m, self.tri), self.code_of(m, self.mad)
        self.assertNotEqual(a, b)
        msg = Message.objects.get(recipient_id=self.tri.id)
        self.assertEqual(msg.sender_id, self.admin.id)
        self.assertIn(a, msg.body)
        self.assertNotIn(b, msg.body)
        self.assertEqual(Message.objects.filter(recipient_id=self.mad.id).count(), 1)

    def test_my_invitations_show_only_my_own_code(self):
        m = self.start()
        inv = self.call(self.tri, "get", "/api/meetings/mine/").json()["invitations"]
        self.assertEqual([i["code"] for i in inv], [self.code_of(m, self.tri)])
        self.assertEqual(self.call(self.cash, "get", "/api/meetings/mine/").json()["invitations"], [])

    def test_join_with_own_code(self):
        m = self.start()
        r = self.join(self.tri, self.code_of(m, self.tri).lower())
        self.assertEqual(r.status_code, 200, r.content)
        j = r.json()
        self.assertEqual(j["me"]["name"], "Trichy")
        self.assertFalse(j["me"]["host"])
        self.assertTrue(j["ice_servers"][0]["urls"])

    def test_someone_elses_code_does_not_work(self):
        m = self.start()
        r = self.join(self.mad, self.code_of(m, self.tri))
        self.assertEqual((r.status_code, r.json()["code"]), (403, "BAD_CODE"))
        self.assertEqual(self.join(self.cash, self.code_of(m, self.tri)).json()["code"], "BAD_CODE")

    def test_wrong_codes_lock_out_after_a_few_tries(self):
        m = self.start()
        for _ in range(6):
            self.assertEqual(self.join(self.tri, "AAAA-BBBB-CCCC").json()["code"], "BAD_CODE")
        r = self.join(self.tri, self.code_of(m, self.tri))
        self.assertEqual((r.status_code, r.json()["code"]), (429, "TOO_MANY_TRIES"))

    def test_cannot_walk_in_without_the_code(self):
        m = self.start()
        r = self.call(self.tri, "post", f"/api/meetings/room/{m['id']}/enter/")
        self.assertEqual(r.json()["code"], "CODE_NEEDED")
        self.assertEqual(self.call(self.cash, "post", f"/api/meetings/room/{m['id']}/enter/").json()["code"], "NOT_INVITED")
        self.assertEqual(self.call(self.cash, "get", f"/api/meetings/room/{m['id']}/poll/").json()["status"], "removed")

    def test_host_enters_without_a_code(self):
        m = self.start()
        r = self.call(self.admin, "post", f"/api/meetings/room/{m['id']}/enter/").json()
        self.assertEqual((r["me"]["peer"], r["me"]["host"]), ("host", True))

    def test_signals_reach_only_the_one_they_are_for(self):
        m = self.start()
        self.join(self.tri, self.code_of(m, self.tri)); self.join(self.mad, self.code_of(m, self.mad))
        host = self.call(self.admin, "get", f"/api/meetings/room/{m['id']}/poll/").json()
        peers = {p["name"]: p["peer"] for p in host["participants"]}
        ok = self.call(self.admin, "post", f"/api/meetings/room/{m['id']}/signal/", {"to": peers["Trichy"], "kind": "offer", "data": {"sdp": "x"}})
        self.assertEqual(ok.status_code, 200)
        got = self.call(self.tri, "get", f"/api/meetings/room/{m['id']}/poll/").json()
        self.assertEqual([(s["from"], s["kind"], s["data"]) for s in got["signals"]], [("host", "offer", {"sdp": "x"})])
        self.assertEqual(self.call(self.mad, "get", f"/api/meetings/room/{m['id']}/poll/").json()["signals"], [])
        again = self.call(self.tri, "get", f"/api/meetings/room/{m['id']}/poll/?signal={got['signals'][0]['id']}").json()
        self.assertEqual(again["signals"], [])

    def test_bad_signals_refused(self):
        m = self.start()
        self.join(self.tri, self.code_of(m, self.tri))
        url = f"/api/meetings/room/{m['id']}/signal/"
        self.assertEqual(self.call(self.tri, "post", url, {"to": "host", "kind": "evil", "data": 1}).json()["code"], "BAD_KIND")
        self.assertEqual(self.call(self.tri, "post", url, {"to": "i999", "kind": "offer", "data": 1}).json()["code"], "BAD_PEER")
        self.assertEqual(self.call(self.tri, "post", url, {"to": "host", "kind": "offer", "data": "x" * 30000}).json()["code"], "TOO_BIG")
        self.assertEqual(self.call(self.cash, "post", url, {"to": "host", "kind": "offer", "data": 1}).json()["code"], "NOT_INVITED")
        self.assertEqual(Signal.objects.count(), 0)

    def test_presence_and_chat(self):
        m = self.start()
        self.join(self.tri, self.code_of(m, self.tri))
        self.call(self.tri, "get", f"/api/meetings/room/{m['id']}/poll/")
        say = self.call(self.tri, "post", f"/api/meetings/room/{m['id']}/chat/", {"text": "  hello all  "})
        self.assertEqual(say.status_code, 201)
        self.assertEqual(self.call(self.tri, "post", f"/api/meetings/room/{m['id']}/chat/", {"text": "  "}).json()["code"], "EMPTY")
        host = self.call(self.admin, "get", f"/api/meetings/room/{m['id']}/poll/").json()
        present = {p["name"]: p["present"] for p in host["participants"]}
        self.assertEqual(present, {"Owner": True, "Trichy": True, "Madurai": False})
        self.assertEqual([(c["name"], c["text"]) for c in host["chat"]], [("Trichy", "hello all")])
        self.assertEqual(self.call(self.admin, "get", f"/api/meetings/room/{m['id']}/poll/?chat={host['chat'][0]['id']}").json()["chat"], [])

    def test_revoked_person_is_removed_and_code_dies(self):
        m = self.start()
        code = self.code_of(m, self.tri)
        self.join(self.tri, code)
        iid = next(i["id"] for i in m["invites"] if i["user_id"] == str(self.tri.id))
        self.assertEqual(self.call(self.admin, "post", f"/api/meetings/host/meetings/{m['id']}/invites/{iid}/revoke/").status_code, 200)
        self.assertEqual(self.call(self.tri, "get", f"/api/meetings/room/{m['id']}/poll/").json()["status"], "removed")
        self.assertEqual(self.join(self.tri, code).json()["code"], "BAD_CODE")
        self.assertEqual(self.call(self.tri, "get", "/api/meetings/mine/").json()["invitations"], [])

    def test_new_invite_replaces_old_code(self):
        m = self.start()
        old = self.code_of(m, self.tri)
        r = self.call(self.admin, "post", f"/api/meetings/host/meetings/{m['id']}/invites/", {"user_id": str(self.tri.id), "label": "Trichy 2"})
        self.assertEqual(r.status_code, 201)
        new = r.json()["invite"]["code"]
        self.assertNotEqual(old, new)
        self.assertEqual(self.join(self.tri, old).json()["code"], "BAD_CODE")
        self.assertEqual(self.join(self.tri, new).status_code, 200)

    def test_ending_closes_the_room_for_everyone(self):
        m = self.start()
        code = self.code_of(m, self.tri)
        self.join(self.tri, code)
        self.assertEqual(self.call(self.admin, "post", f"/api/meetings/host/meetings/{m['id']}/end/").json()["meeting"]["status"], "ended")
        self.assertEqual(self.call(self.tri, "get", f"/api/meetings/room/{m['id']}/poll/").json()["status"], "ended")
        self.assertEqual(self.join(self.tri, code).json()["code"], "ENDED")
        self.assertEqual(self.call(self.tri, "get", "/api/meetings/mine/").json()["invitations"], [])

    def test_a_forgotten_meeting_closes_itself(self):
        import datetime as dt
        from django.utils import timezone
        from dsp_meetings.django_app.models import Meeting
        m = self.start()
        Meeting.objects.filter(pk=m["id"]).update(created_at=timezone.now() - dt.timedelta(hours=13))
        self.assertEqual(self.call(self.tri, "get", "/api/meetings/mine/").json()["invitations"], [])
        self.assertEqual(self.call(self.admin, "get", f"/api/meetings/host/meetings/{m['id']}/").json()["meeting"]["status"], "ended")

    def test_room_is_limited_in_size(self):
        self.on()
        many = [accounts.create_user(self.admin, email=f"m{i}@shop.test", display_name=f"M{i}", role="manager", password="password-123456") for i in range(8)]
        r = self.call(self.admin, "post", "/api/meetings/host/meetings/", {"title": "Big", "invitees": [{"user_id": str(u.id)} for u in many]})
        self.assertEqual(r.json()["code"], "TOO_MANY")
