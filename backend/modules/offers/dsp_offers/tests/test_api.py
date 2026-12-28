import json
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app import service as catalog
from dsp_masters.django_app.models import Tax
from dsp_offers.django_app.models import CouponUse


@override_settings(ROOT_URLCONF="dsp_offers.tests.urls", SALES_AUDIT_SINK="dsp_audit.django_app.sink.record", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record",
                   OFFERS_AUDIT_SINK="dsp_audit.django_app.sink.record")
class OffersCase(TestCase):
    def call(self, method, path, body=None):
        if method == "get":
            return self.client.get("/api/offers/" + path)
        return getattr(self.client, method)("/api/offers/" + path, data=json.dumps(body or {}), content_type="application/json")

    def product(self, name="Sesame 1 ltr", **kw):
        tax = Tax.objects.get(rate_bp=500)
        return catalog.create_product(None, {"name": name, "price": "100", "tax_id": str(tax.id), "unit": "pcs", "stock": "50", "tax_inclusive": False, **kw})

    def bill(self, p, qty="1", **extra):
        return self.client.post("/api/sales/invoices/", data=json.dumps({"lines": [{"product_id": str(p.id), "qty": qty}], "pay": "cash", **extra}), content_type="application/json")

    def offer(self, **kw):
        r = self.call("post", "", {"name": "Offer", "scope": "all", **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["offer"]

    def coupon(self, **kw):
        r = self.call("post", "coupons/", {"code": "SAVE10", "kind": "percent", "percent": "10", **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["coupon"]


class OfferTests(OffersCase):
    def test_create_validate_and_switch_off(self):
        o = self.offer(kind="percent", percent="10")
        self.assertEqual((o["percent_bp"], o["status"]), (1000, "running"))
        for bad in ({"kind": "percent", "percent": "0"}, {"kind": "x"}, {"kind": "bxgy", "buy_qty": 2}, {"kind": "percent", "percent": "5", "scope": "product"},
                    {"kind": "amount", "amount_paise": 0}, {"kind": "percent", "percent": "5", "starts_on": "2026-12-05", "ends_on": "2026-12-01"}):
            self.assertEqual(self.call("post", "", {"name": "Bad", "scope": bad.get("scope", "all"), **bad}).status_code, 400, bad)
        r = self.call("patch", f"{o['id']}/", {"is_active": False})
        self.assertEqual(r.json()["offer"]["status"], "off")
        self.assertTrue(AuditEntry.objects.filter(action="offer.created").exists())
        past = (timezone.localdate() - timedelta(days=2)).isoformat()
        self.assertEqual(self.offer(kind="percent", percent="5", ends_on=past)["status"], "expired")

    def test_preview_and_bill_use_the_best_offer(self):
        p = self.product()
        self.offer(kind="percent", percent="10", name="Ten off")
        self.offer(kind="amount", amount_paise=2500, name="Flat 25")
        pv = self.call("post", "preview/", {"lines": [{"product_id": str(p.id), "qty": "2"}]}).json()
        self.assertEqual((pv["by_product"][str(p.id)], pv["offers_paise"], pv["applied"][0]["name"]), (5000, 5000, "Flat 25"))   # 25 x 2 beats 10% of 200
        inv = self.bill(p, "2").json()["invoice"]
        # 200.00 - 50.00 = 150.00, GST 5% on top = 157.50
        self.assertEqual((inv["subtotal_paise"], inv["discount_paise"], inv["offer_discount_paise"], inv["tax_paise"], inv["total_paise"]), (20000, 5000, 5000, 750, 15750))
        self.assertEqual(inv["offers"][0]["name"], "Flat 25")
        self.assertEqual(inv["lines"][0]["discount_paise"], 5000)

    def test_buy_two_get_one_free_and_a_scheduled_offer_is_ignored(self):
        p = self.product()
        self.offer(kind="bxgy", buy_qty=2, free_qty=1, name="2+1")
        future = (timezone.localdate() + timedelta(days=3)).isoformat()
        self.offer(kind="percent", percent="90", starts_on=future, name="Later")
        inv = self.bill(p, "3").json()["invoice"]
        self.assertEqual((inv["discount_paise"], inv["offers"][0]["name"]), (10000, "2+1"))

    def test_category_scope(self):
        c = catalog.create_category(None, "Oil")
        a, b = self.product("In oil", category_id=str(c.id)), self.product("Not in oil")
        self.offer(kind="percent", percent="10", scope="category", scope_ids=[str(c.id)])
        self.assertEqual(self.bill(a).json()["invoice"]["discount_paise"], 1000)
        self.assertEqual(self.bill(b).json()["invoice"]["discount_paise"], 0)

    def test_plan_lock_hides_offers_and_discounts(self):
        p = self.product()
        self.offer(kind="percent", percent="10")
        with override_settings(OFFERS_FEATURE_CHECK="dsp_offers.tests.test_api.deny"):
            self.assertEqual(self.call("get", "").status_code, 403)
            self.assertEqual(self.bill(p).json()["invoice"]["discount_paise"], 0)
            self.assertEqual(self.call("post", "preview/", {"lines": []}).status_code, 200)
            self.assertEqual(self.bill(p, coupon="SAVE10").json()["code"], "FEATURE_LOCKED")


class CouponTests(OffersCase):
    def test_coupon_discount_min_bill_and_cap(self):
        p = self.product()
        self.coupon(min_bill_paise=15000, max_discount_paise=2000)
        self.assertEqual(self.bill(p, "1", coupon="save10").json()["code"], "BAD_COUPON")              # 100.00 is under the 150.00 minimum
        inv = self.bill(p, "3", coupon="save10").json()["invoice"]                                       # 300.00, 10% = 30 but capped at 20
        self.assertEqual((inv["discount_paise"], inv["coupon_code"], inv["offer_discount_paise"]), (2000, "SAVE10", 0))
        self.assertEqual(inv["total_paise"], 28000 + 1400)                                               # 280.00 + 5% GST
        pv = self.call("post", "preview/", {"lines": [{"product_id": str(p.id), "qty": "1"}], "coupon": "NOPE"}).json()
        self.assertIn("not valid", pv["coupon_error"])

    def test_coupon_comes_after_the_offers(self):
        p = self.product()
        self.offer(kind="percent", percent="50")
        self.coupon(percent="10")
        inv = self.bill(p, "2", coupon="SAVE10").json()["invoice"]     # 200 - 100 (offer) = 100, coupon 10% = 10
        self.assertEqual((inv["offer_discount_paise"], inv["discount_paise"]), (10000, 11000))

    def test_usage_limit_cancel_releases_and_expiry(self):
        p = self.product()
        self.coupon(usage_limit=1)
        first = self.bill(p, coupon="SAVE10").json()["invoice"]
        self.assertEqual(self.bill(p, coupon="SAVE10").json()["code"], "BAD_COUPON")                     # used up
        self.assertEqual(self.call("get", "coupons/").json()["coupons"][0]["status"], "used up")
        self.client.post(f"/api/sales/cancel/{first['id']}/", data=json.dumps({"reason": "wrong item"}), content_type="application/json")
        self.assertTrue(CouponUse.objects.get().released)
        self.assertEqual(self.bill(p, coupon="SAVE10").status_code, 201)                                 # free again
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        c = self.call("post", "coupons/", {"code": "OLD5", "kind": "amount", "amount_paise": 500, "ends_on": past}).json()["coupon"]
        self.assertEqual(c["status"], "expired")
        self.assertIn("expired", self.bill(p, coupon="OLD5").json()["message"])

    def test_code_rules(self):
        self.coupon()
        self.assertEqual(self.call("post", "coupons/", {"code": "save10", "kind": "amount", "amount_paise": 100}).status_code, 409)
        self.assertEqual(self.call("post", "coupons/", {"code": "a b", "kind": "amount", "amount_paise": 100}).status_code, 400)
        self.assertEqual(self.call("post", "coupons/", {"code": "ZERO", "kind": "percent", "percent": "0"}).status_code, 400)


class DiscountLimitTests(OffersCase):
    def test_cashier_limit_and_coupon_exclusive(self):
        p = self.product()
        disc = lambda v: {"discount": {"mode": "percent", "value": v}}
        self.assertEqual(self.call("patch", "settings/", {"cashier_max_percent": "5"}).json()["cashier_max_bp"], 500)
        self.assertEqual(self.call("get", "settings/").json()["cashier_max_percent"], "5")
        # these test calls act as a cashier: sales is told the person cannot give discounts freely
        from dsp_sales.django_app import service as sales
        class Cashier:  # a minimal actor
            id, email = "c1", "c@shop.test"
        ok = sales.create_invoice(Cashier(), {"lines": [{"product_id": str(p.id), "qty": "1"}], "pay": "cash", **disc("5")}, can_discount=False)
        self.assertEqual(ok.discount_paise, 500)
        with self.assertRaises(sales.SalesError) as cm:
            sales.create_invoice(Cashier(), {"lines": [{"product_id": str(p.id), "qty": "1"}], "pay": "cash", **disc("6")}, can_discount=False)
        self.assertEqual(cm.exception.code, "DISCOUNT_LIMIT")
        self.call("patch", "settings/", {"cashier_max_percent": ""})
        with self.assertRaises(sales.SalesError) as cm:
            sales.create_invoice(Cashier(), {"lines": [{"product_id": str(p.id), "qty": "1"}], "pay": "cash", **disc("1")}, can_discount=False)
        self.assertEqual(cm.exception.code, "DISCOUNT_NOT_ALLOWED")
        self.coupon()
        self.assertEqual(self.bill(p, coupon="SAVE10", **disc("1")).json()["code"], "COUPON_AND_DISCOUNT")


def deny(key):
    return False


def _png(size=(40, 30)):
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buf, "PNG")
    return SimpleUploadedFile("g.png", buf.getvalue(), content_type="image/png")


class GiftTests(OffersCase):
    def gift(self, p, **kw):
        r = self.call("post", "gifts/", {"name": "Steel cup", "scope": "product", "scope_ids": [str(p.id)], "buy_qty": 1, **kw})
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["gift"]

    def test_create_validate_edit_and_delete_with_picture(self):
        import os
        p = self.product()
        for bad in ({"name": "x"}, {"scope": "all"}, {"scope_ids": []}, {"buy_qty": 0}, {"stock": -1}):
            body = {"name": "Cup", "scope": "product", "scope_ids": [str(p.id)], "buy_qty": 1, **bad}
            self.assertEqual(self.call("post", "gifts/", body).status_code, 400, bad)
        g = self.gift(p)
        self.assertIsNone(g["image_url"])
        r = self.client.post(f"/api/offers/gifts/{g['id']}/image/", {"file": _png()})
        self.assertEqual(r.status_code, 200, r.content)
        g = r.json()["gift"]
        self.assertIn("/gift-images/", g["thumb_url"])
        img = self.client.get(g["thumb_url"])
        self.assertEqual((img.status_code, img["Content-Type"]), (200, "image/webp"))
        from dsp_offers.django_app import service
        row = service.get_gift(g["id"])
        path = service._media() / row.image_path
        self.assertTrue(os.path.isfile(path))
        # a text file is not a picture
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = self.client.post(f"/api/offers/gifts/{g['id']}/image/", {"file": SimpleUploadedFile("a.png", b"nope", content_type="image/png")})
        self.assertEqual(bad.status_code, 400)
        r = self.call("patch", f"gifts/{g['id']}/", {"name": "Big cup", "buy_qty": 2, "stock": 5})
        self.assertEqual((r.json()["gift"]["name"], r.json()["gift"]["buy_qty"], r.json()["gift"]["stock"]), ("Big cup", 2, 5))
        self.assertEqual(self.call("delete", f"gifts/{g['id']}/").status_code, 200)
        self.assertFalse(os.path.isfile(path))
        self.assertEqual(self.call("get", "gifts/").json()["gifts"], [])
        self.assertEqual(self.client.get(g["thumb_url"]).status_code, 404)
        self.assertTrue(AuditEntry.objects.filter(action="gift.deleted").exists())

    def test_gift_is_earned_per_units_bought_and_goes_on_the_bill(self):
        p, other = self.product(), self.product("Rice 1 kg")
        g = self.gift(p, buy_qty=2)
        line = lambda pr, q: {"product_id": str(pr.id), "qty": q}
        pv = lambda lines: self.call("post", "preview/", {"lines": lines}).json()["gifts"]
        self.assertEqual(pv([line(p, "1")]), [])
        self.assertEqual([(x["name"], x["qty"]) for x in pv([line(p, "5")])], [("Steel cup", 2)])
        self.assertEqual(pv([line(other, "9")]), [])
        inv = self.bill(p, "4").json()["invoice"]
        self.assertEqual([(x["id"], x["name"], x["qty"]) for x in inv["gifts"]], [(g["id"], "Steel cup", 2)])

    def test_spend_gift_is_won_when_the_bill_reaches_the_amount_and_prints_its_worth(self):
        p = self.product()                                                     # price comes from self.product()
        price = p.price_paise
        r = self.call("post", "gifts/", {"name": "Stainless steel plate full size", "trigger": "spend", "min_bill_paise": price * 3, "worth_paise": 600_00})
        self.assertEqual(r.status_code, 201, r.content)
        g = r.json()["gift"]
        self.assertEqual((g["trigger"], g["min_bill_paise"], g["worth_paise"], g["buy_qty"]), ("spend", price * 3, 600_00, 1))
        pv = lambda q: self.call("post", "preview/", {"lines": [{"product_id": str(p.id), "qty": q}]}).json()["gifts"]
        self.assertEqual(pv("2"), [])
        won = pv("3")
        self.assertEqual([(x["name"], x["qty"], x["worth_paise"], x["min_bill_paise"]) for x in won], [("Stainless steel plate full size", 1, 600_00, price * 3)])
        self.assertEqual(len(pv("10")), 1)                                      # one per bill, however big
        inv = self.bill(p, "3").json()["invoice"]
        self.assertEqual((inv["gifts"][0]["worth_paise"], inv["gifts"][0]["min_bill_paise"], inv["gifts"][0]["trigger"]), (600_00, price * 3, "spend"))
        self.assertEqual(self.call("post", "gifts/", {"name": "X", "trigger": "spend", "min_bill_paise": 0}).status_code, 400)
        self.assertEqual(self.call("post", "gifts/", {"name": "X", "trigger": "weird"}).status_code, 400)

    def test_category_scope_stock_and_cancel_restores_it(self):
        from dsp_catalog.django_app.models import Category
        cat = Category.objects.create(name="Edible oil")
        a, b = self.product("Sesame 1 ltr", category_id=str(cat.id)), self.product("Sunflower 5 ltr", category_id=str(cat.id))
        r = self.call("post", "gifts/", {"name": "Bucket", "scope": "category", "scope_ids": [str(cat.id)], "buy_qty": 1, "stock": 2})
        gid = r.json()["gift"]["id"]
        inv = self.client.post("/api/sales/invoices/", data=json.dumps({"lines": [{"product_id": str(a.id), "qty": "1"}, {"product_id": str(b.id), "qty": "3"}], "pay": "cash"}),
                               content_type="application/json").json()["invoice"]
        self.assertEqual(inv["gifts"][0]["qty"], 2)        # 4 units bought but only 2 gifts in stock
        self.assertEqual(self.call("get", "gifts/").json()["gifts"][0]["stock"], 0)
        self.assertEqual(self.call("get", "gifts/").json()["gifts"][0]["status"], "out of stock")
        self.assertEqual(self.call("post", "preview/", {"lines": [{"product_id": str(a.id), "qty": "1"}]}).json()["gifts"], [])
        self.client.post(f"/api/sales/cancel/{inv["id"]}/", data=json.dumps({"reason": "wrong bill"}), content_type="application/json")
        self.assertEqual(self.call("get", "gifts/").json()["gifts"][0]["stock"], 2)
        self.assertTrue(gid)

    def test_off_and_scheduled_gifts_are_not_given_and_old_bills_keep_the_name(self):
        p = self.product()
        g = self.gift(p)
        self.call("patch", f"gifts/{g['id']}/", {"is_active": False})
        self.assertEqual(self.bill(p).json()["invoice"]["gifts"], [])
        self.call("patch", f"gifts/{g['id']}/", {"is_active": True})
        inv = self.bill(p).json()["invoice"]
        self.call("delete", f"gifts/{g['id']}/")
        got = self.client.get(f"/api/sales/invoices/{inv['id']}/").json()["invoice"]
        self.assertEqual(got["gifts"][0]["name"], "Steel cup")
        future = (timezone.localdate() + timedelta(days=3)).isoformat()
        self.gift(p, starts_on=future)
        self.assertEqual(self.bill(p).json()["invoice"]["gifts"], [])


class AutoSpendDiscountTests(OffersCase):
    def test_auto_coupon_applies_by_itself_and_the_best_one_wins(self):
        p = self.product()                                                    # Rs.100 each, 5% GST on top
        c = self.coupon(code="SPEND300", kind="amount", amount_paise=20_00, min_bill_paise=300_00, auto=True)
        self.coupon(code="SPEND500", kind="amount", amount_paise=60_00, min_bill_paise=500_00, auto=True)
        self.assertTrue(c["auto"])
        pv = lambda q, code="": self.call("post", "preview/", {"lines": [{"product_id": str(p.id), "qty": q}], "coupon": code}).json()["coupon"]
        self.assertIsNone(pv("2"))
        self.assertEqual((pv("3")["code"], pv("3")["discount_paise"], pv("3")["auto"]), ("SPEND300", 20_00, True))
        self.assertEqual(pv("5")["code"], "SPEND500")
        inv = self.bill(p, "5").json()["invoice"]
        self.assertEqual((inv["coupon_code"], inv["discount_paise"]), ("SPEND500", 60_00))
        self.assertEqual(self.call("post", "coupons/", {"code": "BAD", "kind": "amount", "amount_paise": 1000, "auto": True}).status_code, 400)   # needs a bill amount

    def test_typed_code_replaces_auto_and_typed_discount_wins_over_it(self):
        p = self.product()
        self.coupon(code="SPEND300", kind="amount", amount_paise=20_00, min_bill_paise=300_00, auto=True)
        self.coupon(code="SAVE10", kind="percent", percent="10")
        pv = self.call("post", "preview/", {"lines": [{"product_id": str(p.id), "qty": "3"}], "coupon": "SAVE10"}).json()["coupon"]
        self.assertEqual(pv["code"], "SAVE10")
        inv = self.bill(p, "3", discount={"mode": "amount", "value": "5"}).json()["invoice"]
        self.assertEqual((inv["coupon_code"], inv["discount_paise"]), ("", 5_00))
