from django.test import SimpleTestCase

from dsp_messaging.core import (ChatError, TelegramClient, WhatsAppClient, advice, flat, invoice_text, mask_number, normalize_number, private_texts,
                                validate_telegram, validate_whatsapp)
from dsp_messaging.tests import fake


class TextTests(SimpleTestCase):
    def test_numbers(self):
        self.assertEqual(normalize_number("98000 00000"), "919800000000")
        self.assertEqual(normalize_number("+91 98000-00000"), "919800000000")
        self.assertEqual(normalize_number("0091 9800000000"), "919800000000")
        self.assertEqual(mask_number("919800001234"), "…1234")

    def test_flat_and_invoice(self):
        self.assertEqual(flat("a\n\n b  \nc"), "a | b | c")
        text = invoice_text({"shop": {"name": "RS"}, "number": "RS-1", "lines": [{"name": "Oil", "qty": "1.5", "total_paise": 15000}],
                             "discount_paise": 500, "total_paise": 14500, "credit_paise": 4500})
        self.assertIn("Oil x 1.5 = ₹150.00", text)
        self.assertIn("Total ₹145.00", text)
        self.assertIn("Due (udhaar) ₹45.00", text)

    def test_hints(self):
        self.assertIn("expired", advice("WHATSAPP_REFUSED", "190"))
        self.assertIn("internet", advice("NETWORK", ""))
        self.assertEqual(advice("X", "99999"), "")


class ValidateTests(SimpleTestCase):
    def test_whatsapp(self):
        good = {"token": "EAAG" + "x" * 40, "phone_id": "123456789012", "waba_id": "987654321", "owner_to": "9800000000"}
        clean, errors = validate_whatsapp(good)
        self.assertEqual(errors, {})
        self.assertEqual(clean["owner_to"], "919800000000")
        _, errors = validate_whatsapp({"token": "short", "phone_id": "abc", "waba_id": "", "owner_to": "12", "tpl_invoice": "Bad Name"})
        self.assertEqual(set(errors), {"token", "phone_id", "waba_id", "owner_to", "tpl_invoice"})

    def test_telegram(self):
        self.assertEqual(validate_telegram({"token": "123456789:" + "A" * 35})[1], {})
        self.assertIn("token", validate_telegram({"token": "nonsense"})[1])


class ClientTests(SimpleTestCase):
    def setUp(self):
        fake.reset()

    def test_whatsapp_template_and_error(self):
        c = WhatsAppClient("TOKEN", "555", transport=fake.transport)
        c.send_template("919800000000", "shop_invoice", "en", ["Line one\nLine two"])
        body = fake.sent()[0]
        self.assertEqual(body["template"]["components"][0]["parameters"][0]["text"], "Line one | Line two")
        fake.fail["/messages"] = (400, {"error": {"code": 131047, "message": "Re-engagement message"}})
        with self.assertRaises(ChatError) as ctx:
            c.send_text("919800000000", "hi")
        self.assertEqual(ctx.exception.ref, "131047")

    def test_network_down(self):
        fake.fail["graph.facebook.com"] = (0, {})
        with self.assertRaises(ChatError) as ctx:
            WhatsAppClient("T", "5", transport=fake.transport).phone_info()
        self.assertEqual(ctx.exception.code, "NETWORK")

    def test_private_texts_only(self):
        ups = [{"update_id": 5, "message": {"text": "ABC", "chat": {"id": 9, "type": "private"}, "from": {"first_name": "Sam"}}},
               {"update_id": 6, "message": {"text": "x", "chat": {"id": 9, "type": "group"}}}, {"update_id": 7}]
        self.assertEqual(private_texts(ups), [(5, "9", "ABC", "Sam")])
        self.assertEqual(TelegramClient("t", fake.transport).me()["username"], "myshop_bot")
