from django.test import SimpleTestCase

from dsp_printing.core import drawer_only, receipt_rows, test_rows, to_escpos, to_text

INV = {"id": "x", "number": "RS00001", "status": "active", "created_at": "2026-11-10T10:00:00+05:30", "cashier_name": "Asha",
       "subtotal_paise": 41000, "discount_paise": 4100, "tax_paise": 1800, "total_paise": 37800, "pay_method": "cash",
       "cash_given_paise": 50000, "change_paise": 12200, "customer_name": "", "customer_phone": "",
       "shop": {"name": "Root & Seed", "address": "1 Main Rd", "phone": "99999", "gstin": "", "footer": "Thank you"},
       "lines": [{"name": "Sesame 500 ml", "qty": "2", "unit": "pcs", "price_paise": 10500, "gross_paise": 21000, "discount_paise": 2100, "total_paise": 18900, "tax_bp": 500, "tax_paise": 900, "tax_inclusive": True}]}


class ReceiptTests(SimpleTestCase):
    def test_text_fits_width(self):
        for width in (48, 32):
            text = to_text(receipt_rows(INV, width), width)
            self.assertTrue(all(len(line) <= width for line in text.splitlines()), text)
            self.assertIn("RS00001", text)
            self.assertIn("378.00", text)

    def test_banners(self):
        self.assertIn("DUPLICATE", to_text(receipt_rows(INV, 48, duplicate=True), 48))
        self.assertIn("CANCELLED", to_text(receipt_rows({**INV, "status": "cancelled"}, 48), 48))

    def test_bytes(self):
        data = to_escpos(receipt_rows(INV, 48), 48, cut=True, drawer="both")
        self.assertTrue(data.startswith(b"\x1b@"))
        self.assertIn(b"\x1bp\x00", data)
        self.assertIn(b"\x1bp\x01", data)
        self.assertTrue(data.endswith(b"\n" * 6 + b"\x1dV\x00"))     # feed to the blade, then a full cut
        self.assertNotIn(b"\x1bp", to_escpos(receipt_rows(INV, 48), 48, cut=False, drawer=""))

    def test_qr_and_drawer_only(self):
        self.assertIn(b"\x1d(k", to_escpos(receipt_rows(INV, 48, qr=True), 48, cut=True))
        self.assertEqual(drawer_only("2")[-5:-2] if False else b"\x1bp\x00" in drawer_only("2"), True)
        self.assertTrue(test_rows(48, 80))


class UdhaarReceiptTests(SimpleTestCase):
    def test_credit_bill_shows_what_is_due(self):
        inv = {**INV, "pay_method": "credit", "cash_given_paise": None, "change_paise": None, "customer_name": "Ravi Kumar", "paid_paise": 5000, "credit_paise": 32800}
        text = to_text(receipt_rows(inv, 48), 48)
        self.assertIn("Customer: Ravi Kumar", text)
        self.assertIn("Paid now", text)
        self.assertIn("ON UDHAAR (DUE)", text)
        self.assertIn("328.00", text)
        self.assertNotIn("Paid by", text)
        self.assertTrue(all(len(line) <= 48 for line in text.splitlines()))


    def test_every_cut_method_and_drawer_signal(self):
        from dsp_printing.core import CUTS, cut_only
        rows = receipt_rows(INV, 48)
        for mode, cmd in CUTS.items():
            self.assertTrue(to_escpos(rows, 48, cut_mode=mode, feed=4).endswith(cmd), mode)
        self.assertNotIn(b"\x1dV", to_escpos(rows, 48, cut=False))
        self.assertTrue(cut_only("partial", 5).endswith(b"\n" * 5 + b"\x1dV\x01"))
        d = drawer_only("all")
        self.assertTrue(b"\x1bp\x00" in d and b"\x1bp\x01" in d and b"\x10\x14\x01\x00\x01" in d)
        self.assertIn(b"\x10\x14", to_escpos(rows, 48, drawer="dle"))


class GiftOnReceiptTests(SimpleTestCase):
    def test_spend_gift_sentence_is_printed(self):
        from dsp_printing.core.escpos import gift_sentence
        money = lambda p: f"{p / 100:.2f}"
        self.assertEqual(gift_sentence({"name": "Steel plate", "qty": 1, "trigger": "spend", "min_bill_paise": 150000, "worth_paise": 60000}, money),
                         "For a purchase of Rs.1500.00 you won: Steel plate (worth Rs.600.00)")
        self.assertEqual(gift_sentence({"name": "Cup", "qty": 2}, money), "Free gift: 2 x Cup")


class PointsOnReceiptTests(SimpleTestCase):
    def test_points_lines(self):
        inv = {"id": "x", "number": "INV1", "created_at": "2026-12-24T10:00:00+00:00", "status": "active", "lines": [], "subtotal_paise": 100000, "discount_paise": 4000, "offer_discount_paise": 0,
               "tax_paise": 0, "total_paise": 96000, "pay_method": "cash", "loyalty": {"earned": 9, "redeemed": 40, "discount_paise": 4000, "balance": 69}, "shop": {}}
        text = to_text(receipt_rows(inv, 48), 48)
        self.assertIn("Points used (40)", text)
        self.assertIn("Points earned 9  Balance 69", text)
        self.assertNotIn("Discount", text)                       # the points discount is not shown a second time as a typed discount
