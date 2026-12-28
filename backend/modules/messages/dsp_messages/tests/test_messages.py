import io
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from dsp_accounts.django_app import service as accounts
from dsp_messages.core import MAX_BODY, clean_body, preview

MEDIA = tempfile.mkdtemp()


class CoreTests(SimpleTestCase):
    def test_clean_and_preview(self):
        self.assertEqual(clean_body("  hi\x00 there\n "), "hi there")
        self.assertEqual(len(clean_body("x" * 5000)), MAX_BODY)
        self.assertEqual(preview("", True), "Picture")
        self.assertEqual(preview("a" * 100, False), "a" * 60 + "…")


def png():
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 30, 30)).save(buf, "PNG")
    return SimpleUploadedFile("p.png", buf.getvalue(), content_type="image/png")


@override_settings(ROOT_URLCONF="dsp_messages.tests.urls", MIDDLEWARE=["dsp_messages.tests.mw.TestUser"],
                   MESSAGES_PEOPLE="config.gates.chat_people", MEDIA_ROOT=MEDIA, CATALOG_MEDIA_ROOT=MEDIA)
class ChatTests(TestCase):
    def setUp(self):
        self.owner = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        self.sam = accounts.create_user(self.owner, email="sam@shop.test", display_name="Sam", role="cashier", password="sam-password-1")
        self.ravi = accounts.create_user(self.owner, email="ravi@shop.test", display_name="Ravi", role="cashier", password="ravi-password-1")

    def hdr(self, user):
        return {"HTTP_X_TEST_USER": str(user.id)}

    def send(self, frm, to, body="", file=None):
        data = {"body": body}
        if file:
            data["file"] = file
        return self.client.post(f"/api/messages/with/{to.id}/", data=data, **self.hdr(frm))

    def test_talk_unread_and_read(self):
        self.assertEqual(self.send(self.owner, self.sam, "Open counter 1 please").status_code, 201)
        self.send(self.owner, self.sam, "and check stock")
        c = self.client.get("/api/messages/", **self.hdr(self.sam)).json()
        self.assertEqual(c["unread"], 2)
        top = c["conversations"][0]
        self.assertEqual((top["name"], top["unread"], top["last"]), ("Owner", 2, "and check stock"))
        self.assertEqual([x["name"] for x in c["conversations"]], ["Owner", "Ravi"])       # a cashier can write to other cashiers too
        t = self.client.get(f"/api/messages/with/{self.owner.id}/", **self.hdr(self.sam)).json()
        self.assertEqual([m["body"] for m in t["messages"]], ["Open counter 1 please", "and check stock"])
        self.assertEqual(self.client.get("/api/messages/unread/", **self.hdr(self.sam)).json()["unread"], 0)
        seen = self.client.get(f"/api/messages/with/{self.sam.id}/", **self.hdr(self.owner)).json()["messages"]
        self.assertTrue(all(m["read"] and m["mine"] for m in seen))

    def test_picture_is_private_to_the_two_people(self):
        r = self.send(self.sam, self.owner, "bill photo", png())
        self.assertEqual(r.status_code, 201, r.content)
        mid = r.json()["message"]["id"]
        self.assertTrue(r.json()["message"]["has_image"])
        self.assertEqual(self.client.get(f"/api/messages/{mid}/image/", **self.hdr(self.owner)).status_code, 200)
        self.assertEqual(self.client.get(f"/api/messages/{mid}/image/?size=thumb", **self.hdr(self.sam)).status_code, 200)
        self.assertEqual(self.client.get(f"/api/messages/{mid}/image/", **self.hdr(self.ravi)).status_code, 404)

    def test_refusals(self):
        self.assertEqual(self.send(self.sam, self.owner, "   ").json()["code"], "EMPTY")
        bad = SimpleUploadedFile("x.png", b"not a picture", content_type="image/png")
        self.assertEqual(self.send(self.sam, self.owner, "", bad).json()["code"], "BAD_IMAGE")
        self.assertEqual(self.send(self.sam, self.sam, "me").status_code, 404)               # not to yourself
        off = accounts.update_user(self.owner, self.ravi, is_active=False)
        self.assertEqual(self.send(self.sam, off, "hi").status_code, 404)                   # not to a switched-off person
