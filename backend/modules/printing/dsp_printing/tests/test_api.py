import json
import os
import tempfile
from unittest import mock

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax
from dsp_printing.django_app import transport
from dsp_printing.django_app.models import PrintLog
from dsp_sales.django_app.models import Invoice


@override_settings(ROOT_URLCONF="dsp_printing.tests.urls", PRINTING_AUDIT_SINK="dsp_audit.django_app.sink.record", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class PrintCase(TestCase):
    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get("/api/printing/" + path)
        return getattr(self.client, method)("/api/printing/" + path, data=json.dumps(body or {}), content_type="application/json")

    def bill(self):
        tax = Tax.objects.get(rate_bp=500)
        p = catalog.create_product(None, {"name": "Sesame 500 ml", "price": "105", "tax_id": str(tax.id), "unit": "pcs", "stock": "10"})
        r = self.client.post("/api/sales/invoices/", data=json.dumps({"lines": [{"product_id": str(p.id), "qty": "1"}], "pay": "cash", "cash_given": "200"}), content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["invoice"]["id"]

    def device(self):
        f = tempfile.NamedTemporaryFile(delete=False)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name


class SettingsTests(PrintCase):
    def test_defaults_and_update(self):
        s = self.call("get", "settings/").json()["settings"]
        self.assertEqual((s["paper_width"], s["transport"], s["copies"], s["chars_per_line"]), (80, "auto", 1, 48))
        r = self.call("patch", "settings/", {"paper_width": 58, "copies": 2, "auto_print": True, "net_host": "192.168.1.50"})
        self.assertEqual(r.status_code, 200, r.content)
        s = r.json()["settings"]
        self.assertEqual((s["paper_width"], s["chars_per_line"], s["auto_print"]), (58, 32, True))

    def test_rejects_bad_values(self):
        for bad in ({"paper_width": 70}, {"transport": "bluetooth"}, {"usb_path": "/etc/passwd"}, {"cups_name": "a b; rm"}, {"copies": 9}, {"auto_print": "yes"}, {"nope": 1}, {"net_host": "a b"}, {"net_port": 0}):
            self.assertEqual(self.call("patch", "settings/", bad).status_code, 400, bad)


class PrintTests(PrintCase):
    def test_print_to_usb_device_and_duplicate(self):
        path = self.device()
        inv = self.bill()
        with mock.patch.object(transport, "USB_PATTERN", __import__("re").compile(".*")):
            self.call("patch", "settings/", {"transport": "usb", "usb_path": path})
        r = self.call("post", f"print/{inv}/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.json()["duplicate"])
        first = open(path, "rb").read()
        self.assertIn(b"\x1bp\x00", first)  # first print of a cash bill opens the drawer
        r = self.call("post", f"print/{inv}/")
        self.assertTrue(r.json()["duplicate"])
        self.assertNotIn(b"\x1bp", open(path, "rb").read())
        self.assertEqual(PrintLog.objects.filter(ok=True, kind="receipt").count(), 2)
        self.assertTrue(self.call("get", f"preview/{inv}/").json()["duplicate"])

    def test_no_printer_is_502(self):
        inv = self.bill()
        with mock.patch.object(transport, "usb_devices", return_value=[]):
            r = self.call("post", f"print/{inv}/")
        self.assertEqual((r.status_code, r.json()["code"]), (502, "NO_PRINTER"))
        self.assertTrue(PrintLog.objects.filter(ok=False).exists())

    def test_cups_uses_list_args(self):
        inv = self.bill()
        self.call("patch", "settings/", {"transport": "cups", "cups_name": "TM-T82"})
        with mock.patch.object(transport.shutil, "which", return_value="/usr/bin/lp"), mock.patch.object(transport.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            self.assertEqual(self.call("post", f"print/{inv}/").status_code, 200)
        args = run.call_args[0][0]
        self.assertEqual(args[:5], ["lp", "-d", "TM-T82", "-o", "raw"])

    def test_network_transport(self):
        import socket, threading
        srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
        got = []
        def serve():
            c, _ = srv.accept()
            got.append(c.recv(65536)); c.close()
        t = threading.Thread(target=serve); t.start()
        self.call("patch", "settings/", {"transport": "network", "net_host": "127.0.0.1", "net_port": srv.getsockname()[1]})
        r = self.call("post", "test/")
        t.join(3); srv.close()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(got and got[0].startswith(b"\x1b@"))

    def test_preview_and_missing_bill(self):
        inv = self.bill()
        self.assertIn("RS00001" if False else "TOTAL", self.call("get", f"preview/{inv}/").json()["text"])
        self.assertEqual(self.call("get", "preview/00000000-0000-0000-0000-000000000000/").status_code, 404)

    def test_copies_and_drawer_button(self):
        path = self.device()
        inv = self.bill()
        with mock.patch.object(transport, "USB_PATTERN", __import__("re").compile(".*")):
            self.call("patch", "settings/", {"transport": "usb", "usb_path": path, "copies": 2, "drawer_pins": "5"})
        self.call("post", f"print/{inv}/")
        self.assertEqual(open(path, "rb").read().count(b"\x1dV\x00"), 2)
        self.assertEqual(self.call("post", "drawer/").status_code, 200)
        self.assertIn(b"\x1bp\x01", open(path, "rb").read())


    def test_cut_method_setting_and_cut_test(self):
        path = self.device()
        with mock.patch.object(transport, "USB_PATTERN", __import__("re").compile(".*")):
            self.call("patch", "settings/", {"transport": "usb", "usb_path": path, "cut_mode": "partial", "feed_lines": 4, "drawer_pins": "all"})
        self.assertEqual(self.call("patch", "settings/", {"cut_mode": "laser"}).status_code, 400)
        self.assertEqual(self.call("patch", "settings/", {"feed_lines": 99}).status_code, 400)
        self.assertEqual(self.call("post", "cut-test/").status_code, 200)
        self.assertTrue(open(path, "rb").read().endswith(b"\n" * 4 + b"\x1dV\x01"))
        open(path, "wb").close()
        self.assertEqual(self.call("post", "cut-test/", {"mode": "esc_i"}).status_code, 200)     # try another way without saving it
        self.assertTrue(open(path, "rb").read().endswith(b"\x1bi"))
        self.assertEqual(self.call("get", "settings/").json()["settings"]["cut_mode"], "partial")
        self.assertEqual(self.call("post", "cut-test/", {"mode": "x"}).status_code, 400)

    def test_detects_a_printer_and_writes_the_setup_script(self):
        import pathlib
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "1-2").mkdir(); (root / "1-2:1.0").mkdir()
            for name, val in (("1-2/idVendor", "0FE6"), ("1-2/idProduct", "811e"), ("1-2/manufacturer", "Rugtek"), ("1-2/product", "POS-80"), ("1-2:1.0/bInterfaceClass", "07")):
                (root / name).write_text(val + "\n")
            (root / "1-3").mkdir(); (root / "1-3:1.0").mkdir(); (root / "1-3:1.0/bInterfaceClass").write_text("03\n")   # a keyboard
            self.assertEqual(transport.usb_printers(root), [{"vendor_id": "0fe6", "product_id": "811e", "name": "Rugtek POS-80"}])
            with mock.patch.object(transport, "usb_devices", return_value=[]):
                self.assertEqual(transport.detect(root)["status"], "no_driver")
            script = transport.linux_setup_script(root)
            self.assertIn('idVendor}=="0fe6"', script)
            self.assertIn("modprobe usblp", script)
        with mock.patch.object(transport, "usb_devices", return_value=[]):
            self.assertEqual(transport.detect(pathlib.Path("/nonexistent"))["status"], "none")
        self.assertEqual(self.call("get", "setup-script/").status_code, 200)
        self.assertIn("detected", self.call("get", "devices/").json())


class SlipTests(PrintCase):
    def test_slip_prints_text_only_and_rejects_bad_input(self):
        path = self.device()
        with mock.patch.object(transport, "USB_PATTERN", __import__("re").compile(".*")):
            self.call("patch", "settings/", {"transport": "usb", "usb_path": path})
        items = [{"left": "Float at the start", "right": "Rs.500.00"}, {"rule": True}, {"text": "Short Rs.10.00", "center": True, "bold": True}]
        r = self.call("post", "slip/", {"title": "SHIFT SLIP", "items": items})
        self.assertEqual(r.status_code, 200, r.content)
        data = open(path, "rb").read()
        self.assertIn(b"SHIFT SLIP", data)
        self.assertIn(b"Float at the start", data)
        self.assertNotIn(b"\x1bp\x00", data)                                   # a slip never opens the drawer
        for bad in ({"items": []}, {"items": "x"}, {"items": [1]}, {"items": [{"nothing": 1}]}, {"items": [{"text": "a"}] * 81}):
            self.assertEqual(self.call("post", "slip/", bad).status_code, 400, bad)
