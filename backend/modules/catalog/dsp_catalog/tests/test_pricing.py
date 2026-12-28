from types import SimpleNamespace

from dsp_catalog.django_app import views
from dsp_catalog.core import parse_optional_rupees, RuleError
from .test_api import CatalogCase


class PricingTests(CatalogCase):
    def test_cost_mrp_margin_and_discount(self):
        p = self.product(price="90", cost="70.50", mrp="100")
        self.assertEqual((p["cost_paise"], p["mrp_paise"], p["margin_paise"], p["discount_bp"]), (7050, 10000, 1950, 1000))

    def test_empty_means_not_entered(self):
        p = self.product(price="90")
        self.assertEqual((p["cost_paise"], p["mrp_paise"], p["margin_paise"], p["discount_bp"]), (None, None, None, 0))
        p = self.product(name="B", price="90", cost="", mrp="")
        self.assertIsNone(p["cost_paise"])

    def test_price_cannot_be_above_mrp_on_create_or_edit(self):
        r = self.call("post", "products/", {"name": "X", "price": "120", "mrp": "100"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "PRICE_ABOVE_MRP"))
        p = self.product(price="90", mrp="100")
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"price": "101"}).json()["code"], "PRICE_ABOVE_MRP")
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"mrp": "80"}).json()["code"], "PRICE_ABOVE_MRP")
        self.assertEqual(self.call("patch", f"products/{p['id']}/", {"price": "100"}).status_code, 200)
        r = self.call("patch", f"products/{p['id']}/", {"mrp": ""})  # clearing the MRP is fine
        self.assertIsNone(r.json()["product"]["mrp_paise"])

    def test_bad_values_and_cost_above_price_allowed(self):
        for bad in ("abc", "-1", "1.234", True):
            self.assertEqual(self.call("post", "products/", {"name": "X", "price": "5", "cost": bad}).status_code, 400, bad)
        self.assertEqual(self.product(name="Loss", price="50", cost="60")["margin_paise"], -1000)  # selling at a loss is allowed

    def test_cost_change_is_audited_as_price_change(self):
        p = self.product(price="90", cost="70")
        self.call("patch", f"products/{p['id']}/", {"cost": "75"})
        self.assertIn("product.price_changed", self.actions())

    def test_cashier_view_leaves_cost_out(self):
        stub = lambda can: SimpleNamespace(dsp_user=SimpleNamespace(can=lambda perm: can))
        self.assertFalse(views._with_cost(stub(False)))
        self.assertTrue(views._with_cost(stub(True)))
        self.assertTrue(views._with_cost(SimpleNamespace(dsp_user=None)))
        from dsp_catalog.django_app import service
        from dsp_catalog.django_app.models import Product
        p = Product.objects.get(pk=self.product(price="90", cost="70")["id"])
        d = service.product_dict(p, with_cost=False)
        self.assertEqual((d["cost_paise"], d["margin_paise"], d["price_paise"]), (None, None, 9000))

    def test_optional_rupees(self):
        self.assertEqual((parse_optional_rupees(None), parse_optional_rupees(" "), parse_optional_rupees("1.5")), (None, None, 150))
