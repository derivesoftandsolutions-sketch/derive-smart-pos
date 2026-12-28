import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app.models import Product, StockMovement
from dsp_purchases.core import line_total
from dsp_purchases.django_app.models import Supplier


@override_settings(ROOT_URLCONF="dsp_purchases.tests.urls", PURCHASES_AUDIT_SINK="dsp_audit.django_app.sink.record",
                   CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class PurchaseCase(TestCase):
    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get("/api/purchases/" + path)
        return getattr(self.client, method)("/api/purchases/" + path, data=json.dumps(body or {}), content_type="application/json")

    def product(self, name="Sesame oil", unit="l", stock=0, cost=None, **kw):
        return Product.objects.create(name=name, unit=unit, price_paise=20000, stock_milli=stock, cost_paise=cost, **kw)

    def supplier(self, name="Ganesh Traders", **kw):
        r = self.call("post", "suppliers/", {"name": name, **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["supplier"]

    def buy(self, p, qty="10", cost="150", **kw):
        return self.call("post", "", {"lines": [{"product_id": str(p.pk), "qty": qty, "cost": cost}], **kw})


class CoreTests(TestCase):
    def test_line_total_rounds_half_up(self):
        self.assertEqual(line_total(2500, 15000), 37500)
        self.assertEqual(line_total(333, 100), 33)      # 33.3 paise
        self.assertEqual(line_total(335, 100), 34)      # 33.5 paise


class SupplierTests(PurchaseCase):
    def test_create_duplicate_phone_gstin_and_hide(self):
        s = self.supplier(phone="98765 43210", gstin="33abcde1234f1z5")
        self.assertEqual((s["phone"], s["gstin"], s["balance_paise"]), ("9876543210", "33ABCDE1234F1Z5", 0))
        self.assertEqual(self.call("post", "suppliers/", {"name": "Other", "phone": "9876543210"}).status_code, 409)
        self.assertEqual(self.call("post", "suppliers/", {"name": "Bad", "gstin": "123"}).status_code, 400)
        self.call("patch", f"suppliers/{s['id']}/", {"is_active": False})
        self.assertEqual(self.call("get", "suppliers/").json()["total"], 0)
        self.assertEqual(self.call("get", "suppliers/?active=all").json()["total"], 1)
        self.assertTrue(AuditEntry.objects.filter(action="supplier.created").exists())


class PurchaseTests(PurchaseCase):
    def test_purchase_adds_stock_updates_cost_and_records_dues(self):
        p, s = self.product(stock=2000, cost=14000), self.supplier()
        r = self.buy(p, "10", "150", supplier_id=s["id"], paid="500", method="cash", bill_no="B-77")
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["purchase"]
        self.assertEqual((d["number"], d["total_paise"], d["paid_paise"], d["due_paise"]), ("PUR-0001", 150000, 50000, 100000))
        p.refresh_from_db()
        self.assertEqual((p.stock_milli, p.cost_paise), (12000, 15000))
        self.assertEqual(StockMovement.objects.filter(product=p, reason="purchase").count(), 1)
        sup = self.call("get", f"suppliers/{s['id']}/").json()
        self.assertEqual(sup["supplier"]["balance_paise"], 100000)
        self.assertEqual(sorted(e["kind"] for e in sup["entries"]), ["payment", "purchase"])

    def test_keep_cost_when_asked_and_numbers_increase(self):
        p = self.product(cost=14000)
        self.assertEqual(self.buy(p, "1", "150", paid="150", method="upi", update_cost=False).status_code, 201)
        p.refresh_from_db()
        self.assertEqual(p.cost_paise, 14000)
        self.assertEqual(self.buy(p, "1", "150", paid="150", method="upi").json()["purchase"]["number"], "PUR-0002")

    def test_validation(self):
        p, s = self.product(), self.supplier()
        self.assertEqual(self.call("post", "", {"lines": []}).status_code, 400)
        self.assertEqual(self.buy(p, "10", "150").json()["code"], "NEED_SUPPLIER")                 # unpaid part needs a supplier
        self.assertEqual(self.buy(p, "1", "150", supplier_id=s["id"], paid="999", method="cash").json()["code"], "OVERPAID")
        self.assertEqual(self.buy(p, "1", "150", paid="150").json()["code"], "BAD_METHOD")
        self.assertEqual(self.buy(p, "0", "150", supplier_id=s["id"]).json()["code"], "BAD_QTY")
        self.assertEqual(self.buy(p, "1", "0", supplier_id=s["id"]).json()["code"], "BAD_COST")
        self.assertEqual(self.buy(p, "1", "5", supplier_id=s["id"], date="2999-01-01").json()["code"], "BAD_DATE")
        self.call("patch", f"suppliers/{s['id']}/", {"is_active": False})
        self.assertEqual(self.buy(p, "1", "5", supplier_id=s["id"]).json()["code"], "SUPPLIER_HIDDEN")
        self.assertEqual(Product.objects.get(pk=p.pk).stock_milli, 0)   # nothing half-saved

    def test_failed_line_saves_nothing(self):
        p = self.product()
        r = self.call("post", "", {"lines": [{"product_id": str(p.pk), "qty": "1", "cost": "5"}, {"product_id": "x", "qty": "1", "cost": "5"}], "paid": "5", "method": "cash"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Product.objects.get(pk=p.pk).stock_milli, 0)

    def test_cancel_takes_stock_back_and_reverses_account(self):
        p, s = self.product(), self.supplier()
        d = self.buy(p, "10", "100", supplier_id=s["id"], paid="400", method="cash").json()["purchase"]
        self.assertEqual(self.call("post", f"{d['id']}/cancel/", {"reason": "x"}).status_code, 400)
        r = self.call("post", f"{d['id']}/cancel/", {"reason": "Wrong supplier"})
        self.assertEqual((r.status_code, r.json()["purchase"]["status"]), (200, "cancelled"))
        self.assertEqual(Product.objects.get(pk=p.pk).stock_milli, 0)
        self.assertEqual(self.call("get", f"suppliers/{s['id']}/").json()["supplier"]["balance_paise"], -40000)   # the 400 paid is the supplier's credit
        self.assertEqual(self.call("post", f"{d['id']}/cancel/", {"reason": "again please"}).status_code, 409)

    def test_cancel_refused_when_stock_already_sold(self):
        p, s = self.product(), self.supplier()
        d = self.buy(p, "10", "100", supplier_id=s["id"]).json()["purchase"]
        Product.objects.filter(pk=p.pk).update(stock_milli=3000)
        r = self.call("post", f"{d['id']}/cancel/", {"reason": "Mistake entry"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.call("get", f"{d['id']}/").json()["purchase"]["status"], "active")
        self.assertEqual(self.call("get", f"suppliers/{s['id']}/").json()["supplier"]["balance_paise"], 100000)

    def test_pay_adjust_and_list_filters(self):
        p, s = self.product(), self.supplier()
        self.buy(p, "10", "100", supplier_id=s["id"])
        r = self.call("post", f"suppliers/{s['id']}/payment/", {"amount_paise": 30000, "method": "bank"})
        self.assertEqual(r.json()["supplier"]["balance_paise"], 70000)
        self.assertEqual(self.call("post", f"suppliers/{s['id']}/payment/", {"amount_paise": 0, "method": "bank"}).status_code, 400)
        self.assertEqual(self.call("post", f"suppliers/{s['id']}/adjust/", {"amount_paise": -10000, "note": "x"}).status_code, 400)
        r = self.call("post", f"suppliers/{s['id']}/adjust/", {"amount_paise": -10000, "note": "Discount given"})
        self.assertEqual(r.json()["supplier"]["balance_paise"], 60000)
        self.assertEqual(self.call("get", "suppliers/?due=1").json()["total_due_paise"], 60000)
        self.assertEqual(self.call("get", f"?supplier={s['id']}").json()["total"], 1)
        self.assertEqual(self.call("get", "?q=PUR-0001").json()["total"], 1)
        self.assertEqual(self.call("get", "?q=zzz").json()["total"], 0)
        # the balance always equals the entries
        e = self.call("get", f"suppliers/{s['id']}/").json()
        self.assertEqual(sum(x["amount_paise"] for x in e["entries"]), e["supplier"]["balance_paise"])

    def test_production_adds_stock_at_production_cost_without_supplier_or_payment(self):
        p = self.product(stock=1000, cost=5000)
        r = self.call("post", "production/", {"lines": [{"product_id": str(p.pk), "qty": "20", "cost": "62.50"}], "supplier_id": "ignored", "paid": "999", "method": "cash"})
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["purchase"]
        self.assertEqual((d["number"], d["kind"], d["total_paise"], d["paid_paise"], d["due_paise"], d["supplier_id"]), ("PRD-0001", "production", 125000, 0, 0, None))
        p.refresh_from_db()
        self.assertEqual((p.stock_milli, p.cost_paise), (21000, 6250))
        self.assertTrue(StockMovement.objects.filter(product=p, reason="production").exists())
        self.assertEqual(self.buy(p, "1", "5", paid="5", method="cash").json()["purchase"]["number"], "PUR-0001")   # separate numbering
        self.assertEqual(self.call("get", "?kind=production").json()["total"], 1)
        self.assertEqual(self.call("get", "").json()["total"], 2)
        c = self.call("post", f"{d['id']}/cancel/", {"reason": "Counted wrong"})
        self.assertEqual(c.status_code, 200)
        self.assertEqual(Product.objects.get(pk=p.pk).stock_milli, 1000 + 1000)   # 1 pcs bought later stays

    @override_settings(PURCHASES_FEATURE_CHECK="dsp_purchases.tests.test_api.deny")
    def test_plan_lock(self):
        self.assertEqual(self.call("get", "").status_code, 403)
        self.assertEqual(self.call("get", "suppliers/").json()["code"], "FEATURE_LOCKED")


def deny(key):
    return False
