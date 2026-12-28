from dsp_messaging.django_app.models import Reminder
from dsp_messaging.tests import fake
from dsp_messaging.tests.test_messaging import Base


class ReminderTests(Base):
    def setUp(self):
        super().setUp()
        fake.DUES.extend([{"name": "Asha Devi", "phone": "9800000001", "due_paise": 125050}, {"name": "Ben", "phone": "9800000002", "due_paise": 40000},
                          {"name": "No Phone", "phone": "12", "due_paise": 900}, {"name": "Paid Up", "phone": "9800000003", "due_paise": 0}])

    def go(self, chans=("whatsapp",), phones=None):
        body = {"channels": list(chans)}
        if phones is not None:
            body["phones"] = phones
        return self.call("post", "send-reminders/", body)

    def texts(self):
        return [b["text"]["body"] for b in fake.sent() if b.get("type") == "text"]

    def test_the_list_has_only_reachable_people_who_owe_money(self):
        rows = self.call("get", "dues/").json()["dues"]
        self.assertEqual([r["phone"] for r in rows], ["919800000001", "919800000002"])      # biggest debt first
        self.assertEqual(rows[0]["due_paise"], 125050)
        self.assertFalse(rows[0]["telegram"])

    def test_whatsapp_reminders_say_how_much_and_from_whom(self):
        self.connect_wa()
        r = self.go().json()
        self.assertEqual((r["sent"], r["failed"]), (2, 0))
        text = [t for t in self.texts() if "Asha" in t][0]
        self.assertIn("Root & Seed", text)
        self.assertIn("₹1,250.50", text)

    def test_nobody_is_reminded_twice_in_a_day(self):
        self.connect_wa()
        self.go()
        before = len(fake.sent())
        r = self.go().json()
        self.assertEqual((r["sent"], r["skipped_recent"]), (0, 2))
        self.assertEqual(len(fake.sent()), before)
        self.assertIsNotNone(self.call("get", "dues/").json()["dues"][0]["reminded_at"])

    def test_only_the_ticked_customers(self):
        self.connect_wa()
        r = self.go(phones=["9800000002"]).json()
        self.assertEqual(r["sent"], 1)
        self.assertEqual(list(Reminder.objects.values_list("phone", flat=True)), ["919800000002"])

    def test_telegram_needs_a_linked_customer(self):
        self.connect_tg()
        r = self.go(("telegram",)).json()
        self.assertEqual((r["sent"], r["skipped_unreachable"]), (0, 2))
        code = self.call("post", "telegram/link-code/", {"phone": "9800000001"}).json()["code"]
        fake.updates.append({"update_id": 20, "message": {"text": code, "chat": {"id": 555, "type": "private"}, "from": {"first_name": "Asha"}}})
        self.call("post", "telegram/poll/")
        self.assertTrue(self.call("get", "dues/").json()["dues"][0]["telegram"])
        r = self.go(("telegram",)).json()
        self.assertEqual(r["sent"], 1)
        self.assertEqual(fake.sent()[-1]["chat_id"], "555")

    def test_the_reminder_template_is_used_then_the_bill_template(self):
        self.connect_wa(tpl_invoice="shop_invoice")
        self.go(phones=["9800000001"])
        self.assertEqual(fake.sent()[-1]["template"]["name"], "shop_invoice")
        self.connect_wa(tpl_invoice="shop_invoice", tpl_reminder="dues_note")
        self.go(phones=["9800000002"])
        self.assertEqual(fake.sent()[-1]["template"]["name"], "dues_note")

    def test_needs_a_connected_channel_a_choice_and_the_plan(self):
        self.assertEqual(self.go().json()["code"], "NOT_CONNECTED")
        self.assertEqual(self.go(()).json()["code"], "NO_CHANNEL")
        self.connect_wa()
        fake.plan_on[0] = False
        self.assertEqual(self.go().status_code, 403)
        self.assertEqual(self.call("get", "dues/").status_code, 403)

    def test_a_dead_token_stops_the_rest_and_nothing_is_marked_reminded(self):
        self.connect_wa()
        fake.fail["'type': 'text'"] = (401, {"error": {"code": 190, "message": "expired"}})
        r = self.go().json()
        self.assertEqual((r["sent"], r["failed"]), (0, 2))
        self.assertEqual(Reminder.objects.count(), 0)
        self.assertEqual(len([b for b in fake.sent() if b.get("type") == "text"]), 1)
