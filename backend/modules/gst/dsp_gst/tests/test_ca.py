import datetime as dt
import io
import json
import re
import unittest
import zipfile

from django.core import mail
from django.test import override_settings

from dsp_gst.core.ca import document_lines, due_date, last_period, state_of
from dsp_gst.core.pdf import PER_PAGE, text_pdf
from dsp_gst.django_app import ca_service
from dsp_gst.django_app.service import GstError

from .test_api import FROM, TO, GstCase, KA_GSTIN

D = dt.date


class PeriodTests(unittest.TestCase):
    def test_monthly(self):
        p = last_period(D(2026, 12, 28), "monthly")
        self.assertEqual((p["from"], p["to"], p["key"], p["label"]), (D(2026, 11, 1), D(2026, 11, 30), "2026-11", "November 2026"))
        p = last_period(D(2027, 1, 1), "monthly")
        self.assertEqual((p["from"], p["to"], p["key"]), (D(2026, 12, 1), D(2026, 12, 31), "2026-12"))
        self.assertEqual(last_period(D(2024, 3, 10), "monthly")["to"], D(2024, 2, 29))

    def test_quarterly(self):
        p = last_period(D(2026, 12, 28), "quarterly")
        self.assertEqual((p["from"], p["to"], p["label"]), (D(2026, 7, 1), D(2026, 9, 30), "Jul to Sep 2026"))
        p = last_period(D(2027, 1, 3), "quarterly")
        self.assertEqual((p["from"], p["to"], p["key"]), (D(2026, 10, 1), D(2026, 12, 31), "2026-q4"))

    def test_due_date_is_the_chosen_day_of_the_next_month(self):
        self.assertEqual(due_date(D(2026, 11, 30), 5), D(2026, 12, 5))
        self.assertEqual(due_date(D(2026, 12, 31), 5), D(2027, 1, 5))
        self.assertEqual(due_date(D(2026, 12, 31), 40), D(2027, 1, 28))

    def test_state_two_days_before(self):
        due = D(2027, 1, 5)
        got = [state_of(D(2027, 1, d), due, False) for d in (1, 2, 3, 4, 5, 6)]
        self.assertEqual(got, ["wait", "wait", "soon", "soon", "due", "overdue"])
        self.assertEqual(state_of(D(2027, 1, 6), due, True), "sent")


class PdfTests(unittest.TestCase):
    def test_is_a_well_formed_pdf_with_the_text(self):
        data = text_pdf(["Hello (world) \\ Rs. 5", "line two"], "T")
        self.assertTrue(data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF"))
        self.assertIn(b"Hello \\(world\\) \\\\ Rs. 5", data)
        xref = int(re.search(rb"startxref\n(\d+)", data).group(1))
        self.assertTrue(data[xref:].startswith(b"xref"))
        for n, off in enumerate(re.findall(rb"(\d{10}) 00000 n", data), 1):          # each offset points at its object
            self.assertTrue(data[int(off):].startswith(f"{n} 0 obj".encode()), n)

    def test_many_lines_make_more_pages(self):
        data = text_pdf([f"row {i}" for i in range(PER_PAGE * 2 + 1)])
        self.assertEqual(data.count(b"/Type /Page "), 3)
        self.assertIn(b"/Count 3", data)

    def test_rupee_sign_and_other_letters_do_not_break_it(self):
        self.assertIn(b"Rs. 5", text_pdf(["₹ 5 नमस्ते"]))


class TextTests(unittest.TestCase):
    def test_invoice_text(self):
        d = {"kind": "invoice", "number": "INV1", "date": "2026-11-02", "time": "10:30", "status": "cancelled", "shop": {"name": "Root", "gstin": "33AAAAA0000A1Z9"},
             "customer": {"name": "KA", "gstin": KA_GSTIN}, "pos": "29", "pay": "cash", "subtotal_paise": 200000, "discount_paise": 0, "tax_paise": 36000, "total_paise": 236000,
             "lines": [{"name": "Spade", "hsn": "8201", "unit": "pcs", "qty_milli": 2000, "price_paise": 100000, "rate_bp": 1800, "total_paise": 236000}]}
        text = "\n".join(document_lines(d))
        for want in ("TAX INVOICE INV1", "CANCELLED", f"GSTIN {KA_GSTIN}", "Spade", "8201", "2 pcs", "1,000.00", "2,360.00", "Place of supply: 29"):
            self.assertIn(want, text)
        self.assertTrue(all(len(l) <= 92 for l in document_lines(d)))


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class CaApiTests(GstCase):
    def cfg(self, **kw):
        r = self.call("patch", "/api/gst/ca/config/", kw)
        return r

    def test_settings_are_checked(self):
        self.assertEqual(self.cfg(on=True).json()["code"], "NEED_CONTACT")
        self.assertEqual(self.cfg(email="nope").json()["code"], "BAD_EMAIL")
        self.assertEqual(self.cfg(phone="12").json()["code"], "BAD_PHONE")
        self.assertEqual(self.cfg(day=31).json()["code"], "BAD_DAY")
        self.assertEqual(self.cfg(auto=True).json()["code"], "NEED_EMAIL")
        r = self.cfg(on=True, name="Mr Rao", email="ca@example.com", phone="98765 43210", day=7)
        self.assertEqual(r.status_code, 200, r.content)
        c = self.call("get", "/api/gst/ca/config/").json()
        self.assertEqual((c["on"], c["email"], c["phone"], c["day"]), (True, "ca@example.com", "9876543210", 7))

    def test_status_off_then_on(self):
        self.assertEqual(ca_service.status(D(2027, 1, 4))["state"], "off")
        self.cfg(on=True, email="ca@example.com", day=5)
        s = ca_service.status(D(2027, 1, 3))
        self.assertEqual((s["state"], s["due"], s["period"]["label"], s["days_left"]), ("soon", "2027-01-05", "December 2026", 2))
        self.assertEqual(ca_service.status(D(2027, 1, 2))["state"], "wait")
        self.assertEqual(ca_service.status(D(2027, 1, 9))["state"], "overdue")

    def test_whatsapp_link(self):
        self.cfg(on=True, name="Rao", phone="9876543210")
        url = ca_service.status(D(2027, 1, 3))["wa_url"]
        self.assertTrue(url.startswith("https://wa.me/919876543210?text="), url)

    def test_zip_has_every_bill_note_and_the_tables(self):
        a = self.bill(self.tool, "2", self.firm)
        gone = self.bill(self.rice, "1", self.local)
        self.call("post", f"/api/sales/cancel/{gone['id']}/", {"reason": "wrong bill"})
        from dsp_sales.django_app.models import InvoiceLine
        line = InvoiceLine.objects.get(invoice__number=a["number"])
        self.call("post", "/api/returns/returns/", {"invoice_id": a["id"], "reason": "faulty", "refund_method": "cash", "items": [{"line_id": line.id, "qty": "1"}]})
        r = self.client.get(f"/api/gst/ca/zip/?from={FROM}&to={TO}")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "application/zip"))
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = z.namelist()
        self.assertIn(f"bills/{a['number']}.pdf", names)
        self.assertIn(f"bills/{gone['number']}.pdf", names)
        self.assertTrue(any(n.startswith("credit-notes/") for n in names))
        self.assertIn("gst/gstr1-b2b.csv", names)
        index = z.read("bills-index.csv").decode()
        self.assertIn("cancelled", index)
        self.assertIn(KA_GSTIN, index)
        self.assertIn(b"TAX INVOICE", z.read(f"bills/{a['number']}.pdf"))
        self.assertIn("Credit notes: 1", z.read("README.txt").decode())
        self.assertEqual(self.client.get("/api/gst/ca/zip/?from=2020-01-01&to=2026-01-01").status_code, 400)

    def test_send_by_email_marks_it_sent(self):
        self.bill(self.tool, "1", self.firm)
        self.cfg(on=True, name="Mr Rao", email="ca@example.com")
        today = dt.date.today()
        per = {"from": today - dt.timedelta(days=1), "to": today + dt.timedelta(days=1), "key": "k1", "label": "this week"}
        res = ca_service.send(None, per)
        self.assertEqual((res["ok"], res["bills"]), (True, 1))
        m = mail.outbox[0]
        self.assertEqual(m.to, ["ca@example.com"])
        self.assertEqual(len(m.attachments), 1)
        self.assertTrue(m.attachments[0][0].endswith(".zip"))
        self.assertIn("1 bills", m.body)
        from dsp_gst.django_app.models import Setting
        self.assertEqual(Setting.objects.get(key="ca_sent_key").value, "k1")

    def test_no_mail_account_is_explained(self):
        self.cfg(on=True, email="ca@example.com")
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend"):
            r = self.call("post", "/api/gst/ca/send/")
            self.assertEqual((r.status_code, r.json()["code"]), (409, "NO_EMAIL_SETUP"))
            self.assertFalse(self.call("get", "/api/gst/ca/").json()["email_ready"])

    def test_failed_send_keeps_it_unsent_and_says_so(self):
        self.cfg(on=True, email="ca@example.com")
        today = dt.date.today()
        per = {"from": today, "to": today, "key": "k2", "label": "x"}
        from unittest import mock
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("no network")):
            with self.assertRaises(GstError) as cm:
                ca_service.send(None, per)
        self.assertEqual(cm.exception.code, "SEND_FAILED")
        from dsp_gst.django_app.models import Setting
        self.assertFalse(Setting.objects.filter(key="ca_sent_key", value="k2").exists())
        self.assertIn("Could not send", Setting.objects.get(key="ca_error").value)

    def test_mark_sent_clears_the_reminder(self):
        self.cfg(on=True, email="ca@example.com")
        s = self.call("get", "/api/gst/ca/").json()
        self.assertNotEqual(s["state"], "sent")
        r = self.call("post", "/api/gst/ca/mark-sent/")
        self.assertEqual(r.json()["state"], "sent")

    def test_auto_send_once_a_day_when_due(self):
        self.cfg(on=True, email="ca@example.com", auto=True, day=5)
        self.assertEqual(len(mail.outbox), 0)
        ca_service.status(D(2027, 1, 4))                          # not yet due
        self.assertEqual(len(mail.outbox), 0)
        s = ca_service.status(D(2027, 1, 5))                      # the day: sends
        self.assertEqual((len(mail.outbox), s["state"]), (1, "sent"))
        ca_service.status(D(2027, 1, 6))
        self.assertEqual(len(mail.outbox), 1)                     # never twice for the same period

    def test_auto_send_failure_is_tried_once_per_day(self):
        self.cfg(on=True, email="ca@example.com", auto=True, day=5)
        from unittest import mock
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("down")) as m:
            s = ca_service.status(D(2027, 1, 5))
            ca_service.status(D(2027, 1, 5))
            self.assertEqual(m.call_count, 1)
            self.assertIn("Could not send", s["error"])
            ca_service.status(D(2027, 1, 6))
            self.assertEqual(m.call_count, 2)


if __name__ == "__main__":
    unittest.main()
