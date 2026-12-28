from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class LinkMastersMigrationTests(TransactionTestCase):
    """Old products carried a plain GST percent; the migration turns it into a link to the matching masters tax rate."""

    def migrate(self, targets):
        ex = MigrationExecutor(connection)
        ex.migrate(targets)
        return ex.loader.project_state(targets).apps

    def test_gst_percent_becomes_a_tax_link_and_back(self):
        before = [("catalog", "0001_initial")]
        after = [("catalog", "0002_link_masters")]
        try:
            old = self.migrate(before)
            Product = old.get_model("catalog", "Product")
            Product.objects.create(name="Oil", price_paise=16500, gst_rate=5)
            Product.objects.create(name="Soap", price_paise=3000, gst_rate=18)
            Product.objects.create(name="Odd", price_paise=100, gst_rate=14)  # not a seeded slab
            Product.objects.create(name="Exempt", price_paise=100, gst_rate=0)
            new = self.migrate(after)
            P, Tax = new.get_model("catalog", "Product"), new.get_model("masters", "Tax")
            rates = {p.name: p.tax.rate_bp for p in P.objects.select_related("tax")}
            self.assertEqual(rates, {"Oil": 500, "Soap": 1800, "Odd": 1400, "Exempt": 0})
            self.assertEqual(Tax.objects.filter(name="GST 14%").count(), 1)  # the missing slab was made
            self.assertEqual(Tax.objects.filter(name="GST 5%").count(), 1)   # the seeded one is reused
            back = self.migrate(before)
            self.assertEqual({p.name: p.gst_rate for p in back.get_model("catalog", "Product").objects.all()},
                             {"Oil": 5, "Soap": 18, "Odd": 14, "Exempt": 0})
        finally:
            self.migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())
