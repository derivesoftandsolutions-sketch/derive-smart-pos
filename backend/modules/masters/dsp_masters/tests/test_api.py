import json

from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_masters.django_app.models import Currency, Tax, Unit


@override_settings(ROOT_URLCONF="dsp_masters.tests.urls", MASTERS_AUDIT_SINK="dsp_audit.django_app.sink.record")
class MastersCase(TestCase):
    def call(self, method, path, body=None):
        data = json.dumps(body) if body is not None else None
        return getattr(self.client, method)("/api/masters/" + path, data=data, content_type="application/json")

    def actions(self):
        return list(AuditEntry.objects.order_by("seq").values_list("action", flat=True))


class SeedTests(MastersCase):
    def test_a_new_shop_starts_with_units_gst_slabs_and_the_rupee(self):
        units = {u["code"]: u["decimals"] for u in self.call("get", "units/").json()["units"]}
        self.assertEqual((units["pcs"], units["kg"], units["g"], units["l"]), (0, 3, 0, 3))
        taxes = [t["rate"] for t in self.call("get", "taxes/").json()["taxes"]]
        self.assertEqual(taxes, ["0", "5", "12", "18", "28"])
        cur = self.call("get", "currencies/").json()["currencies"]
        self.assertEqual([(c["code"], c["symbol"], c["is_default"]) for c in cur], [("INR", "₹", True)])


class BrandTests(MastersCase):
    def test_create_rename_hide_and_names_are_unique_ignoring_case(self):
        r = self.call("post", "brands/", {"name": "  Fortune  "})
        self.assertEqual((r.status_code, r.json()["brand"]["name"]), (201, "Fortune"))
        bid = r.json()["brand"]["id"]
        self.assertEqual(self.call("post", "brands/", {"name": "FORTUNE"}).status_code, 409)
        self.assertEqual(self.call("post", "brands/", {"name": " "}).status_code, 400)
        self.assertEqual(self.call("post", "brands/", {}).status_code, 400)
        other = self.call("post", "brands/", {"name": "Gold Winner"}).json()["brand"]["id"]
        self.assertEqual(self.call("patch", f"brands/{other}/", {"name": "fortune"}).status_code, 409)
        self.assertEqual(self.call("patch", f"brands/{bid}/", {"name": "Fortune Gold"}).status_code, 200)
        self.assertEqual(self.call("patch", f"brands/{bid}/", {"is_active": "no"}).status_code, 400)
        self.call("patch", f"brands/{bid}/", {"is_active": False})
        self.assertEqual([b["name"] for b in self.call("get", "brands/").json()["brands"]], ["Gold Winner"])
        self.assertEqual(len(self.call("get", "brands/?active=all").json()["brands"]), 2)
        self.assertEqual([b["name"] for b in self.call("get", "brands/?active=0").json()["brands"]], ["Fortune Gold"])
        self.assertEqual(self.call("post", "brands/", {"name": "fortune gold"}).status_code, 409)  # a hidden brand still holds its name

    def test_missing_and_odd_ids_are_404_not_a_crash(self):
        for ident in ("0" * 8 + "-0000-0000-0000-" + "0" * 12, "-" * 36):
            self.assertEqual(self.call("patch", f"brands/{ident}/", {}).status_code, 404)
        self.assertEqual(self.call("get", "nothing/").status_code, 404)

    def test_changes_are_audited_and_a_no_change_is_not(self):
        bid = self.call("post", "brands/", {"name": "Fortune"}).json()["brand"]["id"]
        self.call("patch", f"brands/{bid}/", {"name": "Fortune"})
        self.call("patch", f"brands/{bid}/", {"name": "Fortune Gold"})
        self.assertEqual(self.actions(), ["masters.brand_created", "masters.brand_changed"])
        detail = AuditEntry.objects.get(action="masters.brand_changed").detail
        self.assertEqual(detail["name"], ["Fortune", "Fortune Gold"])


class UnitTests(MastersCase):
    def test_create_with_decimals_and_the_code_is_locked(self):
        r = self.call("post", "units/", {"code": "QTL", "name": "Quintal", "decimals": 2})
        self.assertEqual((r.status_code, r.json()["unit"]["code"], r.json()["unit"]["decimals"]), (201, "qtl", 2))
        uid = r.json()["unit"]["id"]
        self.assertEqual(self.call("post", "units/", {"code": "qtl", "name": "Again"}).status_code, 409)
        self.assertEqual(self.call("patch", f"units/{uid}/", {"code": "qt"}).json()["code"], "CODE_LOCKED")
        self.assertEqual(self.call("patch", f"units/{uid}/", {"code": "qtl", "name": "Quintal (100 kg)", "decimals": 3}).status_code, 200)
        self.assertEqual(Unit.objects.get(pk=uid).decimals, 3)

    def test_bad_input_is_refused_and_nothing_is_saved(self):
        n = Unit.objects.count()
        for body in ({"code": "k g", "name": "x"}, {"code": "x", "name": ""}, {"code": "x", "name": "X", "decimals": 4},
                     {"code": "x", "name": "X", "decimals": 1.5}, {"name": "No code"}):
            self.assertEqual(self.call("post", "units/", body).status_code, 400, body)
        self.assertEqual(Unit.objects.count(), n)


class TaxTests(MastersCase):
    def test_rate_is_exact_and_hsn_is_optional(self):
        r = self.call("post", "taxes/", {"name": "Edible oil", "rate": "5", "hsn": "1512"})
        self.assertEqual((r.status_code, r.json()["tax"]["rate_bp"], r.json()["tax"]["rate"], r.json()["tax"]["hsn"]), (201, 500, "5", "1512"))
        r = self.call("post", "taxes/", {"name": "Half slab", "rate": "2.5"})
        self.assertEqual((r.json()["tax"]["rate_bp"], r.json()["tax"]["hsn"]), (250, ""))
        tid = r.json()["tax"]["id"]
        self.assertEqual(self.call("patch", f"taxes/{tid}/", {"rate": 3}).json()["tax"]["rate"], "3")
        self.assertEqual(Tax.objects.get(pk=tid).rate_bp, 300)

    def test_bad_input_and_duplicate_names(self):
        for body in ({"name": "X", "rate": "abc"}, {"name": "X", "rate": 2.5}, {"name": "X", "rate": "101"}, {"name": "X", "rate": "1.234"},
                     {"name": "X", "rate": "5", "hsn": "12"}, {"name": "X"}, {"rate": "5"}):
            self.assertEqual(self.call("post", "taxes/", body).status_code, 400, body)
        self.assertEqual(self.call("post", "taxes/", {"name": "gst 5%", "rate": "5"}).status_code, 409)  # the seeded "GST 5%"

    def test_ordered_by_rate(self):
        self.call("post", "taxes/", {"name": "Cess", "rate": "1"})
        self.assertEqual([t["rate"] for t in self.call("get", "taxes/").json()["taxes"]], ["0", "1", "5", "12", "18", "28"])


class CurrencyTests(MastersCase):
    def test_new_currency_is_not_the_default_and_the_default_can_move(self):
        r = self.call("post", "currencies/", {"code": "usd", "symbol": "$", "name": "US Dollar"})
        self.assertEqual((r.status_code, r.json()["currency"]["code"], r.json()["currency"]["is_default"], r.json()["currency"]["decimals"]), (201, "USD", False, 2))
        usd = r.json()["currency"]["id"]
        self.assertEqual(self.call("patch", f"currencies/{usd}/", {"is_default": True}).status_code, 200)
        self.assertEqual(list(Currency.objects.filter(is_default=True).values_list("code", flat=True)), ["USD"])
        self.assertEqual([c["code"] for c in self.call("get", "currencies/").json()["currencies"]], ["USD", "INR"])  # default first

    def test_the_default_cannot_be_hidden_or_unset_directly(self):
        inr = Currency.objects.get(code="INR")
        for body in ({"is_active": False}, {"is_default": False}):
            r = self.call("patch", f"currencies/{inr.id}/", body)
            self.assertEqual((r.status_code, r.json()["code"]), (400, "DEFAULT_NEEDED"), body)
        self.assertTrue(Currency.objects.get(code="INR").is_default)

    def test_a_hidden_currency_made_default_comes_back(self):
        usd = self.call("post", "currencies/", {"code": "USD", "symbol": "$", "name": "US Dollar"}).json()["currency"]["id"]
        self.call("patch", f"currencies/{usd}/", {"is_active": False})
        r = self.call("patch", f"currencies/{usd}/", {"is_default": True}).json()["currency"]
        self.assertEqual((r["is_default"], r["is_active"]), (True, True))

    def test_codes_are_unique_and_bad_input_is_refused(self):
        self.assertEqual(self.call("post", "currencies/", {"code": "inr", "symbol": "₹", "name": "Again"}).status_code, 409)
        for body in ({"code": "IN", "symbol": "x", "name": "n"}, {"code": "ABC", "symbol": "", "name": "n"}, {"code": "ABC", "symbol": "x"},
                     {"code": "ABC", "symbol": "x", "name": "n", "decimals": 9}, {"code": "ABC", "symbol": "x", "name": "n", "is_default": "yes"}):
            self.assertEqual(self.call("post", "currencies/", body).status_code, 400, body)

    def test_the_first_currency_of_an_empty_table_becomes_the_default(self):
        Currency.objects.all().delete()
        r = self.call("post", "currencies/", {"code": "AED", "symbol": "د.إ", "name": "Dirham"}).json()["currency"]
        self.assertTrue(r["is_default"])
