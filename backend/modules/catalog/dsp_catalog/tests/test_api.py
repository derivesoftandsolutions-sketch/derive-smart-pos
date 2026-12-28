import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app.models import Product, StockMovement
from dsp_masters.django_app.models import Brand, Tax, Unit


@override_settings(ROOT_URLCONF="dsp_catalog.tests.urls", CATALOG_AUDIT_SINK="dsp_audit.django_app.sink.record")
class CatalogCase(TestCase):
    def call(self, method, path, body=None):
        data = json.dumps(body) if body is not None else None
        return getattr(self.client, method)("/api/catalog/" + path, data=data, content_type="application/json")

    def tax_id(self, percent: int = 5) -> str:
        return str(Tax.objects.get(rate_bp=percent * 100).id)  # the masters seed GST 0, 5, 12, 18 and 28 percent

    def product(self, **kw):
        body = {"name": "Sunflower Oil 1L", "price": "165", "tax_id": self.tax_id(5), "unit": "pcs", "stock": "10", **kw}
        r = self.call("post", "products/", body)
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["product"]

    def actions(self):
        return list(AuditEntry.objects.order_by("seq").values_list("action", flat=True))


class CategoryTests(CatalogCase):
    def test_create_rename_hide_and_names_are_unique_ignoring_case(self):
        r = self.call("post", "categories/", {"name": "  Oils "})
        self.assertEqual((r.status_code, r.json()["category"]["name"]), (201, "Oils"))
        cid = r.json()["category"]["id"]
        self.assertEqual(self.call("post", "categories/", {"name": "OILS"}).status_code, 409)
        self.assertEqual(self.call("post", "categories/", {"name": " "}).status_code, 400)
        self.call("post", "categories/", {"name": "Rice"})
        self.assertEqual(self.call("patch", f"categories/{cid}/", {"name": "rice"}).status_code, 409)
        self.assertEqual(self.call("patch", f"categories/{cid}/", {"name": "Edible oils", "is_active": False}).status_code, 200)
        names = [c["name"] for c in self.call("get", "categories/").json()["categories"]]
        self.assertEqual(names, ["Edible oils", "Rice"])
        self.assertEqual(self.call("patch", f"categories/{cid}/", {"is_active": "no"}).status_code, 400)
        self.assertEqual(self.call("patch", "categories/" + "0" * 8 + "-0000-0000-0000-" + "0" * 12 + "/", {}).status_code, 404)
        self.assertEqual(self.call("patch", "categories/" + "-" * 36 + "/", {}).status_code, 404)  # not a real id: 404, not a crash


class ProductTests(CatalogCase):
    def test_create_stores_paise_and_an_opening_movement(self):
        p = self.product(price="49.50", stock="2.5", unit="kg", code="OIL1", barcode="8901", hsn="1514")
        self.assertEqual((p["price_paise"], p["stock"], p["unit"], p["gst_rate"], p["hsn"]), (4950, "2.5", "kg", "5", "1514"))
        self.assertEqual((p["gst_rate_bp"], p["tax_name"]), (500, "GST 5%"))
        m = StockMovement.objects.get()
        self.assertEqual((m.reason, m.delta_milli, m.balance_milli), ("opening", 2500, 2500))
        self.assertIn("product.created", self.actions())

    def test_bad_input_is_refused_and_nothing_is_saved(self):
        bad = [{"name": ""}, {"price": "-1"}, {"price": 1.5}, {"tax_id": "0" * 8 + "-0000-0000-0000-" + "0" * 12}, {"tax_id": "nope"}, {"brand_id": "nope"}, {"unit": "bag"}, {"stock": "2.5", "unit": "pcs"},
               {"hsn": "12"}, {"code": "a b"}, {"category_id": "0" * 8 + "-0000-0000-0000-" + "0" * 12}, {"price": None}]
        for patch in bad:
            body = {"name": "X", "price": "10", **patch}
            self.assertEqual(self.call("post", "products/", body).status_code, 400, patch)
        self.assertEqual(Product.objects.count(), 0)
        self.assertEqual(self.call("post", "products/", {"name": "X"}).status_code, 400)  # no price

    def test_code_and_barcode_are_unique_but_empty_ones_do_not_clash(self):
        self.product(name="A", code="C1", barcode="B1")
        self.assertEqual(self.call("post", "products/", {"name": "B", "price": "1", "code": "C1"}).json()["code"], "CODE_TAKEN")
        self.assertEqual(self.call("post", "products/", {"name": "B", "price": "1", "barcode": "B1"}).status_code, 409)
        self.product(name="C"); self.product(name="D")  # two products with no code or barcode: fine
        self.assertEqual(Product.objects.count(), 3)

    def test_edit_changes_only_what_was_sent_and_a_price_change_is_audited_with_old_and_new(self):
        p = self.product()
        r = self.call("patch", f"products/{p['id']}/", {"price": "170.00"})
        self.assertEqual((r.status_code, r.json()["product"]["price_paise"], r.json()["product"]["name"]), (200, 17000, "Sunflower Oil 1L"))
        entry = AuditEntry.objects.filter(action="product.price_changed").get()
        self.assertEqual(entry.detail["changes"]["price_paise"], [16500, 17000])
        self.call("patch", f"products/{p['id']}/", {"price": "170"})  # same value: no new audit line
        self.assertEqual(self.actions().count("product.price_changed"), 1)
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"tax_id": "99"}).status_code, 400)
        self.assertEqual(Product.objects.get().tax.rate_bp, 500)

    def test_stock_cannot_be_edited_directly_and_the_unit_is_locked_while_stock_exists(self):
        p = self.product(stock="10")
        self.call("patch", f"products/{p['id']}/", {"stock": "99", "stock_milli": 99000})
        self.assertEqual(Product.objects.get().stock_milli, 10000)
        r = self.call("patch", f"products/{p['id']}/", {"unit": "kg"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "UNIT_LOCKED"))
        self.call("post", f"products/{p['id']}/stock/", {"change": "-10", "reason": "correction"})
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"unit": "kg"}).status_code, 200)

    def test_deactivating_hides_it_from_the_default_list_but_keeps_it(self):
        p = self.product()
        self.call("patch", f"products/{p['id']}/", {"is_active": False})
        self.assertEqual(self.call("get", "products/").json()["total"], 0)
        self.assertEqual(self.call("get", "products/?active=all").json()["total"], 1)
        self.assertEqual(self.call("get", "products/?active=0").json()["total"], 1)
        self.assertEqual(self.call("get", f"products/{p['id']}/").json()["product"]["is_active"], False)

    def test_search_filter_and_paging(self):
        cat = self.call("post", "categories/", {"name": "Oils"}).json()["category"]["id"]
        self.product(name="Sunflower Oil", code="SO1", barcode="111", category_id=cat)
        self.product(name="Basmati Rice", barcode="222")
        self.product(name="Salt")
        get = lambda q: self.call("get", "products/?" + q).json()
        self.assertEqual([p["name"] for p in get("q=oil")["products"]], ["Sunflower Oil"])
        self.assertEqual(get("q=SO1")["total"], 1)
        self.assertEqual(get("barcode=222")["products"][0]["name"], "Basmati Rice")
        self.assertEqual(get("barcode=22")["total"], 0)  # exact match only
        self.assertEqual(get(f"category={cat}")["total"], 1)
        self.assertEqual(get("category=none")["total"], 2)
        self.assertEqual(get("category=not-an-id")["total"], 0)
        page = get("limit=2&offset=2")
        self.assertEqual((page["total"], [p["name"] for p in page["products"]]), (3, ["Sunflower Oil"]))
        self.assertEqual(get("limit=abc")["total"], 3)
        self.assertEqual(get("q=" + "%25")["total"], 0)  # a % in the search is just text


class StockTests(CatalogCase):
    def test_add_and_remove_stock_keeps_a_history_with_the_balance(self):
        p = self.product(stock="10")
        r = self.call("post", f"products/{p['id']}/stock/", {"change": "5", "reason": "purchase", "note": "bill 77"})
        self.assertEqual((r.status_code, r.json()["product"]["stock"], r.json()["movement"]["balance"]), (201, "15", "15"))
        self.call("post", f"products/{p['id']}/stock/", {"change": "-3", "reason": "damage"})
        rows = self.call("get", f"products/{p['id']}/movements/").json()["movements"]
        self.assertEqual([(m["change"], m["balance"], m["reason"]) for m in rows], [("-3", "12", "damage"), ("5", "15", "purchase"), ("10", "10", "opening")])
        self.assertEqual(rows[1]["note"], "bill 77")
        self.assertEqual(self.actions().count("stock.adjusted"), 2)

    def test_cannot_go_below_zero_unless_the_shop_allows_it(self):
        p = self.product(stock="2")
        r = self.call("post", f"products/{p['id']}/stock/", {"change": "-3", "reason": "correction"})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "WOULD_GO_NEGATIVE"))
        self.assertEqual(Product.objects.get().stock_milli, 2000)
        self.assertEqual(StockMovement.objects.count(), 1)
        self.call("patch", "settings/", {"allow_negative_stock": True})
        self.assertEqual(self.call("post", f"products/{p['id']}/stock/", {"change": "-3", "reason": "correction"}).status_code, 201)
        self.assertEqual(Product.objects.get().stock_milli, -1000)

    def test_bad_adjustments_change_nothing(self):
        p = self.product(stock="2")
        for body in [{"change": "0", "reason": "purchase"}, {"change": "1.5", "reason": "purchase"}, {"change": "x", "reason": "purchase"},
                     {"change": "1", "reason": "opening"}, {"change": "1", "reason": "gift"}, {"change": "1"}, {"reason": "purchase"},
                     {"change": "1", "reason": "purchase", "note": "n" * 201}, {"change": 1.5, "reason": "purchase"}]:
            self.assertEqual(self.call("post", f"products/{p['id']}/stock/", body).status_code, 400, body)
        self.assertEqual((Product.objects.get().stock_milli, StockMovement.objects.count()), (2000, 1))

    def test_untracked_products_refuse_stock_changes_and_are_never_low(self):
        p = self.product(track_stock=False, stock="")
        r = self.call("post", f"products/{p['id']}/stock/", {"change": "1", "reason": "purchase"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "NOT_TRACKED"))
        self.assertEqual((p["low_stock"], p["out_of_stock"]), (False, False))

    def test_low_and_out_flags_follow_the_levels(self):
        a = self.product(name="A", stock="25")
        b = self.product(name="B", stock="20")
        c = self.product(name="C", stock="3", reorder="5")
        d = self.product(name="D", stock="")
        rows = {p["name"]: p for p in self.call("get", "products/").json()["products"]}
        self.assertEqual([rows[n]["low_stock"] for n in "ABCD"], [False, True, True, True])
        self.assertEqual([rows[n]["out_of_stock"] for n in "ABCD"], [False, False, False, True])
        self.assertEqual([p["name"] for p in self.call("get", "products/?low=1").json()["products"]], ["B", "C", "D"])
        self.call("patch", "settings/", {"low_stock_default": 5})
        self.assertEqual([p["name"] for p in self.call("get", "products/?low=1").json()["products"]], ["C", "D"])

    def test_a_missing_product_is_a_404(self):
        ghost = "0" * 8 + "-0000-0000-0000-" + "0" * 12
        for method, path in [("get", f"products/{ghost}/"), ("post", f"products/{ghost}/stock/"), ("get", f"products/{ghost}/movements/")]:
            self.assertEqual(self.call(method, path, {} if method == "post" else None).status_code, 404, path)


class SettingsTests(CatalogCase):
    def test_defaults_and_validation(self):
        r = self.call("get", "settings/").json()
        self.assertEqual(r["settings"], {"low_stock_default": 20, "allow_negative_stock": False, "barcode_prefix": "P", "item_code_auto": True,
                                       "item_code_prefix": "ITM", "item_code_prefix_shared": False, "item_code_digits": 4, "next_item_code": "ITM0001"})
        self.assertIn("kg", r["units"])
        for bad in [{"low_stock_default": -1}, {"low_stock_default": "x"}, {"low_stock_default": 1.5}, {"low_stock_default": True},
                    {"allow_negative_stock": "yes"}, {"low_stock_default": 10 ** 9}]:
            self.assertEqual(self.call("patch", "settings/", bad).status_code, 400, bad)
        self.assertEqual(self.call("get", "settings/").json()["settings"]["low_stock_default"], 20)
        self.assertEqual(self.call("patch", "settings/", {"low_stock_default": "7"}).json()["settings"]["low_stock_default"], 7)
        entry = AuditEntry.objects.filter(action="catalog.settings_changed").get()
        self.assertEqual(entry.detail, {"low_stock_default": [20, 7]})


class MastersLinkTests(CatalogCase):
    def test_a_product_takes_its_brand_tax_and_unit_from_the_masters(self):
        brand = Brand.objects.create(name="Fortune", name_key="fortune")
        half = Tax.objects.create(name="Half slab", name_key="half slab", rate_bp=250, hsn="1512")
        p = self.product(brand_id=str(brand.id), tax_id=str(half.id), unit="kg", stock="1.5")
        self.assertEqual((p["brand_name"], p["gst_rate"], p["gst_rate_bp"], p["tax_name"]), ("Fortune", "2.5", 250, "Half slab"))
        self.assertEqual(self.call("get", f"products/?brand={brand.id}").json()["total"], 1)
        self.assertEqual(self.call("get", f"products/?brand=none").json()["total"], 0)
        r = self.call("patch", f"products/{p['id']}/", {"brand_id": "", "tax_id": ""})
        self.assertEqual((r.json()["product"]["brand_id"], r.json()["product"]["gst_rate_bp"]), ("", 0))

    def test_a_product_without_a_tax_has_no_tax(self):
        p = self.product(tax_id="")
        self.assertEqual((p["tax_id"], p["gst_rate_bp"], p["gst_rate"]), ("", 0, "0"))

    def test_hidden_masters_cannot_be_chosen_but_a_product_that_has_one_keeps_it(self):
        brand = Brand.objects.create(name="Old", name_key="old")
        p = self.product(brand_id=str(brand.id))
        Brand.objects.filter(pk=brand.pk).update(is_active=False)
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"brand_id": str(brand.id), "name": "Renamed"}).status_code, 200)  # unchanged
        other = self.product(name="Other", code="O1")
        r = self.call("patch", f"products/{other['id']}/", {"brand_id": str(brand.id)})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "BAD_BRAND"))
        Tax.objects.filter(rate_bp=1800).update(is_active=False)
        self.assertEqual(self.call("patch", f"products/{other['id']}/", {"tax_id": self.tax_id(18)}).json()["code"], "BAD_TAX")

    def test_a_hidden_unit_is_refused_for_new_products_but_old_ones_still_work(self):
        p = self.product(unit="kg", stock="2")
        Unit.objects.filter(code="kg").update(is_active=False)
        r = self.call("post", "products/", {"name": "New", "price": "1", "unit": "kg"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "BAD_UNIT"))
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"name": "Same unit", "unit": "kg"}).status_code, 200)
        self.assertEqual(self.call("post", f"products/{p['id']}/stock/", {"change": "0.5", "reason": "purchase"}).status_code, 201)  # still 3 decimals
        self.assertEqual(self.call("get", f"products/{p['id']}/").json()["product"]["unit_decimals"], 3)

    def test_a_unit_added_in_the_masters_is_usable_at_once(self):
        Unit.objects.create(code="qtl", name="Quintal", decimals=2)
        self.assertEqual(self.product(name="Rice bag", unit="qtl", stock="1.25")["stock"], "1.25")
        self.assertEqual(self.call("post", "products/", {"name": "Bad", "price": "1", "unit": "qtl", "stock": "1.255"}).status_code, 400)


class ScanCodeTests(CatalogCase):
    def test_a_new_product_can_get_its_own_scan_code(self):
        a = self.product(name="Sesame Oil 500 ml", auto_barcode=True)
        b = self.product(name="Sesame Oil 1 l", auto_barcode=True)
        self.assertEqual((a["barcode"], b["barcode"]), ("P00000001", "P00000002"))
        self.assertEqual(self.call("get", "products/?barcode=P00000002").json()["products"][0]["name"], "Sesame Oil 1 l")  # what a scanner types
        self.assertIn("product.created", self.actions())

    def test_without_the_switch_no_code_is_made_and_a_typed_barcode_is_kept(self):
        self.assertEqual(self.product(name="Plain")["barcode"], "")
        self.assertEqual(self.product(name="Pack", barcode="8901234567890", auto_barcode=True)["barcode"], "8901234567890")
        self.assertEqual(self.product(name="Off", auto_barcode=False)["barcode"], "")  # only an explicit true counts
        self.assertEqual(self.product(name="Str", auto_barcode="true")["barcode"], "")

    def test_codes_already_taken_are_skipped_never_clashed(self):
        self.product(name="Typed by hand", barcode="P00000001")
        self.product(name="Item code", code="P00000002")
        self.assertEqual(self.product(name="Auto", auto_barcode=True)["barcode"], "P00000003")

    def test_generate_for_an_existing_product_once_only(self):
        p = self.product(name="Old product")
        r = self.call("post", f"products/{p['id']}/barcode/")
        self.assertEqual((r.status_code, r.json()["product"]["barcode"]), (201, "P00000001"))
        again = self.call("post", f"products/{p['id']}/barcode/")
        self.assertEqual((again.status_code, again.json()["code"]), (409, "CODE_EXISTS"))
        self.assertEqual(Product.objects.get(pk=p["id"]).barcode, "P00000001")
        self.assertIn("product.barcode_generated", self.actions())
        self.assertEqual(self.call("post", "products/" + "0" * 8 + "-0000-0000-0000-" + "0" * 12 + "/barcode/").status_code, 404)

    def test_the_prefix_is_a_setting(self):
        self.assertEqual(self.call("patch", "settings/", {"barcode_prefix": "oil"}).json()["settings"]["barcode_prefix"], "OIL")
        self.assertEqual(self.product(name="Sesame", auto_barcode=True)["barcode"], "OIL00000001")
        self.assertEqual(self.call("patch", "settings/", {"barcode_prefix": ""}).json()["settings"]["barcode_prefix"], "")
        self.assertEqual(self.product(name="No prefix", auto_barcode=True)["barcode"], "00000002")
        for bad in ("TOOLONGX", "a b", "₹", 5):
            self.assertEqual(self.call("patch", "settings/", {"barcode_prefix": bad}).status_code, 400, bad)

    def test_the_item_code_also_finds_a_product_when_scanned(self):
        self.product(name="Coded", code="OIL1")
        self.assertEqual(self.call("get", "products/?barcode=OIL1").json()["total"], 1)
        self.assertEqual(self.call("get", "products/?barcode=NOPE").json()["total"], 0)
