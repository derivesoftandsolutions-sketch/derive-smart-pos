import json

from django.core import mail
from django.test import TestCase, override_settings

from dsp_accounts.django_app import service as accounts
from dsp_messaging.django_app import channels, contacts, vault
from dsp_messaging.django_app.models import Channel, Optin, SendLog
from dsp_messaging.tests import fake

TOKEN = "EAAGsecrettoken" + "x" * 40
TG_TOKEN = "123456789:" + "A" * 35
WA = {"token": TOKEN, "phone_id": "123456789012", "waba_id": "987654321", "owner_to": "9800000000"}
INV = "11111111-1111-1111-1111-111111111111"


@override_settings(ROOT_URLCONF="dsp_messaging.tests.urls", MIDDLEWARE=["dsp_messaging.tests.mw.TestUser"],
                   MESSAGING_TRANSPORT="dsp_messaging.tests.fake.transport", MESSAGING_FEATURE_CHECK="dsp_messaging.tests.fake.feature",
                   MESSAGING_INVOICE="dsp_messaging.tests.fake.invoice", MESSAGING_CUSTOMERS="dsp_messaging.tests.fake.customers",
                   MESSAGING_SHOP="dsp_messaging.tests.fake.shop", MESSAGING_DUES="dsp_messaging.tests.fake.dues", MESSAGING_SUPPORT={"email": "help@derive.test", "phone": "+91 99999 00000", "whatsapp": "+91 99999 00000"})
class Base(TestCase):
    def setUp(self):
        fake.reset()
        self.owner = accounts.create_owner("owner@shop.test", "Owner", "owner-password-1")
        fake.INVOICES[INV] = {"id": INV, "number": "RS-7", "status": "active", "customer_phone": "9800000001", "shop": {"name": "Root & Seed"},
                              "lines": [{"name": "Groundnut oil", "qty": "2", "total_paise": 30000}], "total_paise": 30000}

    def call(self, method, path, body=None):
        h = {"HTTP_X_TEST_USER": str(self.owner.id)}
        fn = getattr(self.client, method)
        if body is None:
            return fn(f"/api/messaging/{path}", **h)
        return fn(f"/api/messaging/{path}", data=json.dumps(body), content_type="application/json", **h)

    def connect_wa(self, **extra):
        return self.call("put", "channels/whatsapp/", {**WA, **extra})

    def connect_tg(self):
        self.call("put", "channels/telegram/", {"token": TG_TOKEN})
        code = channels.owner_code()
        fake.updates.append({"update_id": 10, "message": {"text": f"/start {code}", "chat": {"id": 777, "type": "private"}, "from": {"first_name": "Owner"}}})
        return self.call("post", "telegram/poll/")


class ConnectTests(Base):
    def test_whatsapp_connects_and_sends_test_template(self):
        r = self.connect_wa().json()
        self.assertEqual(r["state"], "connected")
        self.assertEqual(r["config"]["display_number"], "+91 98000 00000")
        first = fake.sent()[0]
        self.assertEqual((first["to"], first["template"]["name"]), ("919800000000", "hello_world"))

    def test_token_never_comes_back_and_is_encrypted(self):
        r = self.connect_wa()
        self.assertNotIn(TOKEN, r.content.decode())
        self.assertNotIn(TOKEN, self.call("get", "").content.decode())
        self.assertEqual(self.call("get", "").json()["whatsapp"]["token_hint"], "…" + TOKEN[-4:])
        stored = Channel.objects.get(pk="whatsapp")
        self.assertNotIn(TOKEN, stored.secret)
        self.assertNotIn(TOKEN, json.dumps(stored.config))
        self.assertEqual(vault.unseal(stored.secret)["token"], TOKEN)

    def test_blank_token_keeps_the_saved_one(self):
        self.connect_wa()
        r = self.call("put", "channels/whatsapp/", {**WA, "token": "", "tpl_invoice": "shop_invoice"}).json()
        self.assertEqual(r["state"], "connected")
        self.assertEqual(r["config"]["tpl_invoice"], "shop_invoice")
        self.assertEqual(vault.unseal(Channel.objects.get(pk="whatsapp").secret)["token"], TOKEN)

    def test_wrong_values_are_refused_before_anything_is_sent(self):
        r = self.call("put", "channels/whatsapp/", {"token": "x", "phone_id": "a", "waba_id": "", "owner_to": "1"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json()["fields"]), {"token", "phone_id", "waba_id", "owner_to"})
        self.assertEqual(fake.calls, [])
        self.assertFalse(Channel.objects.exists())

    def test_expired_token_needs_attention_with_advice(self):
        fake.fail["fields=display_phone_number"] = (401, {"error": {"code": 190, "message": "Error validating access token"}})
        r = self.connect_wa().json()
        self.assertEqual(r["state"], "attention")
        self.assertIn("permanent token", r["advice"])
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"}).json()["code"], "NOT_CONNECTED")

    def test_missing_hello_world_falls_back_to_text(self):
        fake.fail["'name': 'hello_world'"] = (400, {"error": {"code": 132001, "message": "Template does not exist"}})
        self.assertEqual(self.connect_wa().json()["state"], "connected")
        self.assertEqual(fake.sent()[-1]["type"], "text")

    def test_test_message_failure_is_reported(self):
        fake.fail["/messages"] = (400, {"error": {"code": 131030, "message": "not in allowed list"}})
        r = self.connect_wa().json()
        self.assertEqual(r["state"], "attention")
        self.assertIn("test number", r["advice"])

    def test_template_not_approved_is_a_warning_not_a_failure(self):
        r = self.connect_wa(tpl_invoice="shop_invoice", tpl_offer="summer_sale").json()
        self.assertEqual(r["state"], "connected")
        self.assertEqual(len(r["config"]["warnings"]), 1)
        self.assertIn("summer_sale", r["config"]["warnings"][0])

    def test_telegram_needs_the_owner_to_link_then_connects(self):
        r = self.call("put", "channels/telegram/", {"token": TG_TOKEN}).json()
        self.assertEqual(r["state"], "attention")
        self.assertEqual(len(r["owner_code"]), 8)
        self.assertEqual(r["config"]["bot_username"], "myshop_bot")
        r = self.connect_tg().json()["telegram"]
        self.assertEqual(r["state"], "connected")
        self.assertEqual(fake.sent()[-1]["chat_id"], "777")
        self.assertNotIn("owner_code", r)

    def test_bad_telegram_token(self):
        fake.fail["/getMe"] = (401, {"ok": False, "error_code": 401, "description": "Unauthorized"})
        r = self.call("put", "channels/telegram/", {"token": TG_TOKEN}).json()
        self.assertEqual(r["state"], "attention")
        self.assertIn("BotFather", r["advice"])

    def test_pause_resume_disconnect(self):
        self.connect_wa()
        self.assertEqual(self.call("post", "channels/whatsapp/pause/", {"paused": True}).json()["state"], "paused")
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"}).json()["code"], "PAUSED")
        self.assertEqual(self.call("post", "channels/whatsapp/pause/", {"paused": False}).json()["state"], "connected")
        self.assertEqual(self.call("delete", "channels/whatsapp/").json()["state"], "off")
        self.assertFalse(Channel.objects.exists())

    def test_unreadable_secret_after_key_change(self):
        self.connect_wa()
        with override_settings(MESSAGING_VAULT_KEY="another-key"):
            r = self.call("get", "").json()["whatsapp"]
        self.assertEqual(r["state"], "attention")
        self.assertIn("Enter it again", r["problem"])


class SendTests(Base):
    def test_invoice_by_whatsapp_uses_the_bill_number(self):
        self.connect_wa()
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"}).status_code, 200)
        body = fake.sent()[-1]
        self.assertEqual((body["to"], body["type"]), ("919800000001", "text"))
        self.assertIn("Groundnut oil x 2 = ₹300.00", body["text"]["body"])

    def test_invoice_uses_the_template_when_one_is_set(self):
        self.connect_wa(tpl_invoice="shop_invoice")
        self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp", "to": "98000 00009"})
        body = fake.sent()[-1]
        self.assertEqual((body["to"], body["template"]["name"]), ("919800000009", "shop_invoice"))
        self.assertIn("RS-7", body["template"]["components"][0]["parameters"][0]["text"])

    def test_invoice_without_a_number_or_cancelled_or_unknown(self):
        self.connect_wa()
        fake.INVOICES[INV]["customer_phone"] = ""
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"}).json()["code"], "NO_NUMBER")
        fake.INVOICES[INV]["status"] = "cancelled"
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp", "to": "9800000001"}).json()["code"], "CANCELLED")
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": "nope", "channel": "whatsapp"}).status_code, 404)

    def test_invoice_by_telegram_needs_a_linked_customer(self):
        self.connect_tg()
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "telegram"}).json()["code"], "NO_TELEGRAM_LINK")
        code = self.call("post", "telegram/link-code/", {"phone": "9800000001", "name": "Asha"}).json()
        self.assertEqual(code["bot"], "myshop_bot")
        fake.updates.append({"update_id": 11, "message": {"text": code["code"], "chat": {"id": 555, "type": "private"}, "from": {"first_name": "Asha"}}})
        self.assertEqual(self.call("post", "telegram/poll/").json()["linked"], 1)
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "telegram"}).status_code, 200)
        self.assertEqual(fake.sent()[-1]["chat_id"], "555")

    def test_a_failure_shows_plain_advice_and_a_dead_token_stops_the_channel(self):
        self.connect_wa()
        fake.fail["/messages"] = (401, {"error": {"code": 190, "message": "Token expired"}})
        r = self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"})
        self.assertEqual(r.status_code, 502)
        self.assertIn("permanent token", r.json()["message"])
        self.assertEqual(self.call("get", "").json()["whatsapp"]["state"], "attention")

    def test_a_bad_recipient_does_not_stop_the_channel(self):
        self.connect_wa()
        fake.fail["/messages"] = (400, {"error": {"code": 131026, "message": "Undeliverable"}})
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"}).status_code, 502)
        self.assertEqual(self.call("get", "").json()["whatsapp"]["state"], "connected")

    def test_log_keeps_no_text_and_no_whole_number(self):
        self.connect_wa()
        self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"})
        row = SendLog.objects.filter(kind="invoice").first()
        self.assertEqual(row.to_masked, "…0001")
        dump = json.dumps(self.call("get", "log/").json())
        self.assertNotIn("9800000001", dump)
        self.assertNotIn("Groundnut", dump)
        self.assertNotIn(TOKEN, dump)


class OfferTests(Base):
    def test_offers_go_only_to_people_who_agreed(self):
        self.connect_wa()
        self.call("post", "contacts/", {"phone": "9800000001", "name": "Asha", "whatsapp": True})
        self.call("post", "contacts/", {"phone": "9800000002", "name": "Ben", "whatsapp": False})
        before = len(fake.sent())
        r = self.call("post", "send-offer/", {"text": "10% off on all oils this week", "channels": ["whatsapp"]}).json()
        self.assertEqual((r["sent"], r["failed"]), (1, 0))
        out = fake.sent()[before:]
        self.assertEqual([b["to"] for b in out], ["919800000001"])

    def test_offer_needs_text_and_a_connected_channel(self):
        self.assertEqual(self.call("post", "send-offer/", {"text": "  ", "channels": ["whatsapp"]}).json()["code"], "EMPTY")
        self.assertEqual(self.call("post", "send-offer/", {"text": "Sale", "channels": ["whatsapp"]}).json()["code"], "NOT_CONNECTED")
        self.assertEqual(self.call("post", "send-offer/", {"text": "Sale", "channels": []}).json()["code"], "NO_CHANNEL")

    def test_offer_uses_the_offer_template(self):
        self.connect_wa(tpl_offer="summer_sale")
        self.call("post", "contacts/", {"phone": "9800000001", "whatsapp": True})
        self.call("post", "send-offer/", {"text": "Flat 10% off", "channels": ["whatsapp"]})
        self.assertEqual(fake.sent()[-1]["template"]["name"], "summer_sale")

    def test_dead_token_stops_the_rest_of_the_batch(self):
        self.connect_wa()
        for i in range(3):
            self.call("post", "contacts/", {"phone": f"980000010{i}", "whatsapp": True})
        fake.fail["'type': 'text'"] = (401, {"error": {"code": 190, "message": "expired"}})
        r = self.call("post", "send-offer/", {"text": "Sale", "channels": ["whatsapp"]}).json()
        self.assertEqual((r["sent"], r["failed"]), (0, 3))
        self.assertEqual(len([b for b in fake.sent() if b.get("type") == "text"]), 1)

    def test_telegram_offer_and_stop(self):
        self.connect_tg()
        code = self.call("post", "telegram/link-code/", {"phone": "9800000001"}).json()["code"]
        fake.updates.append({"update_id": 12, "message": {"text": code, "chat": {"id": 555, "type": "private"}, "from": {"first_name": "Asha"}}})
        self.call("post", "telegram/poll/")
        r = self.call("post", "send-offer/", {"text": "Sale", "channels": ["telegram"]}).json()
        self.assertEqual(r["sent"], 1)
        fake.updates.append({"update_id": 13, "message": {"text": "STOP", "chat": {"id": 555, "type": "private"}, "from": {"first_name": "Asha"}}})
        self.call("post", "telegram/poll/")
        self.assertEqual(self.call("post", "send-offer/", {"text": "Sale 2", "channels": ["telegram"]}).json()["sent"], 0)

    def test_contacts_merge_customers_and_consent(self):
        self.call("post", "contacts/", {"phone": "9800000001", "whatsapp": True})
        rows = {c["phone"]: c for c in self.call("get", "contacts/").json()["contacts"]}
        self.assertTrue(rows["919800000001"]["whatsapp"])
        self.assertFalse(rows["919800000002"]["whatsapp"])
        o = Optin.objects.get(phone="919800000001")
        self.assertEqual(o.whatsapp_by, "owner@shop.test")
        self.assertIsNotNone(o.whatsapp_at)
        self.assertEqual(self.call("post", "contacts/", {"phone": "12"}).status_code, 400)

    def test_telegram_cannot_be_switched_on_by_the_shop(self):
        self.call("post", "contacts/", {"phone": "9800000001", "telegram": True})
        self.assertFalse(Optin.objects.get(phone="919800000001").telegram)


class PlanAndHelpTests(Base):
    def test_plan_without_messaging_locks_everything_but_help(self):
        fake.plan_on[0] = False
        self.assertEqual(self.call("put", "channels/whatsapp/", WA).json()["code"], "FEATURE_LOCKED")
        self.assertEqual(self.call("post", "send-offer/", {"text": "x", "channels": ["whatsapp"]}).status_code, 403)
        self.assertEqual(self.call("post", "contacts/", {"phone": "9800000001", "whatsapp": True}).status_code, 403)
        self.assertFalse(self.call("get", "summary/").json()["enabled"])
        self.assertEqual(self.call("post", "tickets/", {"kind": "setup", "contact_name": "Sam", "contact_phone": "9800000009"}).status_code, 201)

    def test_plan_dropped_after_connecting_stops_sending(self):
        self.connect_wa()
        fake.plan_on[0] = False
        self.assertEqual(self.call("post", "send-invoice/", {"invoice_id": INV, "channel": "whatsapp"}).status_code, 403)

    def test_help_request_emails_us_with_diagnostics_but_no_secrets(self):
        fake.fail["/messages"] = (400, {"error": {"code": 131030, "message": "not in allowed list"}})
        self.connect_wa()
        r = self.call("post", "tickets/", {"kind": "help", "channel": "whatsapp", "contact_name": "Sam", "contact_phone": "9800000009", "notes": "Not working"})
        self.assertEqual(r.status_code, 201)
        data = r.json()
        self.assertTrue(data["ticket"]["emailed"])
        self.assertEqual(data["contact"]["whatsapp_link"], "https://wa.me/919999900000")
        self.assertEqual(data["ticket"]["diagnostics"]["recent_errors"][0]["ref"], "131030")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["help@derive.test"])
        for text in (mail.outbox[0].body, json.dumps(data)):
            self.assertNotIn(TOKEN, text)
            self.assertNotIn("919800000000", text)

    def test_help_can_leave_diagnostics_out(self):
        r = self.call("post", "tickets/", {"kind": "help", "contact_name": "Sam", "contact_email": "sam@shop.test", "include_diagnostics": False}).json()
        self.assertEqual(r["ticket"]["diagnostics"], {})

    def test_help_needs_a_name_and_a_way_to_reach_them(self):
        r = self.call("post", "tickets/", {"kind": "help", "contact_name": "", "contact_phone": "", "contact_email": "bad"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json()["fields"]), {"contact_name", "contact_email"})
        r = self.call("post", "tickets/", {"kind": "help", "contact_name": "Sam"})
        self.assertEqual(set(r.json()["fields"]), {"contact_phone"})

    def test_admin_lists_the_tickets(self):
        self.call("post", "tickets/", {"kind": "setup", "contact_name": "Sam", "contact_phone": "9800000009"})
        r = self.call("get", "tickets/").json()
        self.assertEqual(r["tickets"][0]["kind"], "setup")
        self.assertIn("channels", r["diagnostics"])


class AccessTests(TestCase):
    """Who may do what, with the host's real route rules and role table."""
    def allowed(self, role, path, method):
        from django.conf import settings
        from dsp_accounts.core import guard, permissions as P
        need = guard.decide(path, method, settings.ACCOUNTS_ROUTES).permission
        return P.allows(P.permissions_for(role, None, P.build_role_permissions(settings.ACCOUNTS_ROLE_PERMISSIONS)), need)

    def test_cashier_and_manager_can_only_send_a_bill(self):
        for role in ("cashier", "manager"):
            self.assertTrue(self.allowed(role, "/api/messaging/summary/", "GET"))
            self.assertTrue(self.allowed(role, "/api/messaging/send-invoice/", "POST"))
            for path, m in (("/api/messaging/", "GET"), ("/api/messaging/channels/whatsapp/", "PUT"), ("/api/messaging/send-offer/", "POST"),
                            ("/api/messaging/contacts/", "POST"), ("/api/messaging/tickets/", "POST"), ("/api/messaging/log/", "GET")):
                self.assertFalse(self.allowed(role, path, m), (role, path))

    def test_admin_can_do_everything(self):
        for path, m in (("/api/messaging/", "GET"), ("/api/messaging/channels/telegram/", "PUT"), ("/api/messaging/send-offer/", "POST")):
            self.assertTrue(self.allowed("admin", path, m))
