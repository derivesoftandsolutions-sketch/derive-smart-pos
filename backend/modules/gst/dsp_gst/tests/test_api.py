import json

from django.test import TestCase, override_settings

from dsp_catalog.django_app import service as catalog
from dsp_customers.django_app import service as customers
from dsp_masters.django_app.models import Tax
from dsp_store.django_app import service as store

import datetime
FROM = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
TO = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
SHOP_GSTIN = "33AAAAA0000A1Z9"        # Tamil Nadu
KA_GSTIN = "29BBBBB1111B1ZJ"          # Karnataka


@override_settings(ROOT_URLCONF="dsp_gst.tests.urls", GST_SOURCE="config.gst_source", GST_AUDIT_SINK="", GST_FEATURE_CHECK="",
                   SALES_AUDIT_SINK="", RETURNS_AUDIT_SINK="", CATALOG_AUDIT_SINK="", STORE_AUDIT_SINK="", CUSTOMERS_AUDIT_SINK="")
class GstCase(TestCase):
    def setUp(self):
        store.update_profile(None, {"name": "Root and Seed", "gstin": SHOP_GSTIN})
        t5, _ = Tax.objects.get_or_create(name_key="gst5", defaults={"name": "GST 5%", "rate_bp": 500, "hsn": "1001"})
        t18, _ = Tax.objects.get_or_create(name_key="gst18", defaults={"name": "GST 18%", "rate_bp": 1800, "hsn": "8201"})
        self.rice = catalog.create_product(None, {"name": "Rice", "price": "105", "tax_id": str(t5.id), "unit": "kg", "stock": "500", "tax_inclusive": True, "hsn": "1001"})
        self.tool = catalog.create_product(None, {"name": "Spade", "price": "1000", "tax_id": str(t18.id), "unit": "pcs", "stock": "50", "tax_inclusive": False, "hsn": "8201"})
        self.local = customers.create_customer(None, {"name": "Local", "phone": "9000000001"})
        self.firm = customers.create_customer(None, {"name": "KA Traders", "phone": "9000000002", "gstin": KA_GSTIN})
        self.away = customers.create_customer(None, {"name": "Away", "phone": "9000000003", "state_code": "29"})

    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type="application/json")

    def bill(self, product, qty, customer=None):
        body = {"lines": [{"product_id": str(product.id), "qty": qty}], "pay": "cash"}
        if customer:
            body["customer_id"] = str(customer.id)
        r = self.call("post", "/api/sales/invoices/", body)
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["invoice"]

    def report(self):
        r = self.call("get", f"/api/gst/report/?from={FROM}&to={TO}")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()


class CustomerTests(GstCase):
    def test_gstin_sets_state_and_is_checked(self):
        self.assertEqual(self.firm.state_code, "29")
        self.assertEqual(self.firm.gstin, KA_GSTIN)
        from dsp_customers.django_app.service import CustomersError
        with self.assertRaises(Exception) as cm:
            customers.create_customer(None, {"name": "Bad", "phone": "9000000009", "gstin": "29BBBBB1111B1ZX"})
        self.assertIn("GSTIN", str(cm.exception))
        with self.assertRaises(Exception):
            customers.create_customer(None, {"name": "Mix", "phone": "9000000008", "gstin": KA_GSTIN, "state_code": "33"})

    def test_customer_api_returns_them(self):
        r = self.call("patch", f"/api/customers/{self.local.id}/", {"gstin": KA_GSTIN})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual((r.json()["customer"]["gstin"], r.json()["customer"]["state_code"]), (KA_GSTIN, "29"))


class ReportTests(GstCase):
    def test_off_by_default_but_reports_still_work(self):
        self.assertFalse(self.call("get", "/api/gst/settings/").json()["enabled"])

    def test_bills_land_in_the_right_tables(self):
        a = self.bill(self.rice, "2", self.local)          # 2 kg, Rs.210 incl 5%: same state, B2C small
        b = self.bill(self.tool, "1", self.firm)           # Rs.1180 to a Karnataka firm: B2B, IGST
        c = self.bill(self.tool, "1", self.away)           # to Karnataka consumer, small: B2CS with IGST
        self.assertEqual((a["place_of_supply"], b["place_of_supply"], c["place_of_supply"], b["customer_gstin"]), ("33", "29", "29", KA_GSTIN))
        rep = self.report()
        self.assertEqual([r["number"] for r in rep["b2b"]], [b["number"]])
        self.assertEqual((rep["b2b"][0]["igst_paise"], rep["b2b"][0]["taxable_paise"], rep["b2b"][0]["value_paise"]), (18000, 100000, 118000))
        rows = {(r["pos"], r["rate_bp"]): r for r in rep["b2cs"]}
        self.assertEqual((rows[("33", 500)]["cgst_paise"] + rows[("33", 500)]["sgst_paise"], rows[("33", 500)]["taxable_paise"]), (1000, 20000))
        self.assertEqual(rows[("29", 1800)]["igst_paise"], 18000)
        self.assertEqual(rep["net"]["taxable_paise"], 20000 + 100000 + 100000)
        tax = sum(l["tax_paise"] for i in (a, b, c) for l in i["lines"])
        self.assertEqual(rep["net"]["cgst_paise"] + rep["net"]["sgst_paise"] + rep["net"]["igst_paise"], tax)
        self.assertEqual(rep["checks"], [])

    def test_cancelled_bills_are_left_out_and_returns_are_netted(self):
        a = self.bill(self.tool, "2", self.firm)           # Rs.2360, IGST 360
        gone = self.bill(self.tool, "1", self.firm)
        self.assertEqual(self.call("post", f"/api/sales/cancel/{gone['id']}/", {"reason": "wrong bill"}).status_code, 200)
        from dsp_sales.django_app.models import InvoiceLine
        line = InvoiceLine.objects.get(invoice__number=a["number"])
        r = self.call("post", "/api/returns/returns/", {"invoice_id": a["id"], "reason": "faulty", "refund_method": "cash", "items": [{"line_id": line.id, "qty": "1"}]})
        self.assertEqual(r.status_code, 201, r.content)
        rep = self.report()
        self.assertEqual(len(rep["b2b"]), 1)
        self.assertEqual([(n["gstin"], n["invoice_number"], n["igst_paise"]) for n in rep["cdnr"]], [(KA_GSTIN, a["number"], 18000)])
        self.assertEqual((rep["net"]["taxable_paise"], rep["net"]["igst_paise"]), (100000, 18000))
        self.assertEqual(rep["gstr3b"]["tax_payable_paise"], 18000)
        self.assertEqual(rep["hsn"][0]["qty_milli"], 1000)

    def test_missing_shop_details_are_flagged(self):
        store.update_profile(None, {"gstin": ""})
        self.bill(self.tool, "1")
        codes = {c["code"] for c in self.report()["checks"]}
        self.assertIn("NO_SHOP_GSTIN", codes)

    def test_bad_dates(self):
        for q in ("", "from=2026-02-01&to=2026-01-01", "from=2020-01-01&to=2026-01-01", "from=x&to=y"):
            r = self.call("get", f"/api/gst/report/?{q}")
            self.assertEqual((r.status_code, r.json()["code"]), (400, "BAD_DATE"), q)


class ExportTests(GstCase):
    def test_csv_downloads(self):
        self.bill(self.tool, "1", self.firm)
        self.bill(self.rice, "1", self.local)
        for t in ("b2b", "b2cl", "b2cs", "cdnr", "cdnur", "hsn", "summary"):
            r = self.client.get(f"/api/gst/export/?table={t}&from={FROM}&to={TO}")
            self.assertEqual(r.status_code, 200, t)
            self.assertIn("text/csv", r["Content-Type"])
        body = self.client.get(f"/api/gst/export/?table=b2b&from={FROM}&to={TO}").content.decode()
        self.assertIn(KA_GSTIN, body)
        self.assertIn("29-Karnataka", body)
        self.assertIn("1000.00", body)
        self.assertEqual(self.client.get(f"/api/gst/export/?table=zzz&from={FROM}&to={TO}").status_code, 400)

    def test_formula_cells_are_defused(self):
        from dsp_gst.django_app.exports import _safe, rupees
        self.assertEqual(_safe("=1+1"), "'=1+1")
        self.assertEqual((rupees(-5), rupees(123456), rupees(0)), ("-0.05", "1234.56", "0.00"))


class SettingsTests(GstCase):
    def test_save_and_refuse(self):
        r = self.call("patch", "/api/gst/settings/", {"enabled": True, "filing": "quarterly", "b2cl_limit_paise": 250_000_00})
        self.assertEqual(r.status_code, 200, r.content)
        s = self.call("get", "/api/gst/settings/").json()
        self.assertEqual((s["enabled"], s["filing"], s["b2cl_limit_paise"]), (True, "quarterly", 250_000_00))
        for body in ({"enabled": "yes"}, {"filing": "daily"}, {"b2cl_limit_paise": -1}, {"b2cl_limit_paise": True}):
            self.assertEqual(self.call("patch", "/api/gst/settings/", body).status_code, 400, body)

    def test_limit_moves_bills_between_tables(self):
        self.call("patch", "/api/gst/settings/", {"b2cl_limit_paise": 100_000})
        self.bill(self.tool, "1", self.away)                # Rs.1180 > Rs.1000 limit, other state, unregistered
        rep = self.report()
        self.assertEqual((len(rep["b2cl"]), len(rep["b2cs"])), (1, 0))

    def test_locked_plan(self):
        with override_settings(GST_FEATURE_CHECK="dsp_gst.tests.test_api.deny"):
            self.assertEqual(self.call("patch", "/api/gst/settings/", {"enabled": True}).status_code, 403)
            self.assertEqual(self.call("get", "/api/gst/report/?from=2026-01-01&to=2026-01-31").status_code, 403)


def deny(_key):
    return False
