# catalog

Products, categories and stock for a local shop app. Needs the `masters` module (brands, units and tax rates are chosen from it).

## What it does
- **Products:** name, optional item code and barcode (each unique), category, brand, unit, selling price, tax rate, optional HSN code,
  "price already includes GST" switch (per product), stock counting on or off, optional low-stock level.
- **Money and quantities are exact:** the price is kept as whole paise, the quantity as whole thousandths. No floating point.
  Prices accept at most two decimals; a unit decides how many decimals a quantity may have (pcs 0, kg and l 3, g and ml 0, m 2).
- **Stock changes only by adding a history row** (`StockMovement`: change, balance after, reason, note, who). Opening stock is the
  first row. A change that would go below zero is refused unless the shop turns "allow selling below zero stock" on.
  Several people changing the same product at the same time are safe (checked with 40 at once).
- **Low stock:** a product at or below its own level (else the shop-wide level, default 20) shows "Only N left"; at zero "Out of stock".
- **Products are never deleted**, only hidden, so old bills keep their product.
- **Audit:** product created, product edited (with old and new values, prices as `product.price_changed`), stock adjusted, category
  changes, setting changes go to the audit sink.
- **Who may do what** is the host's route table: reading needs `catalog.view` (cashier, manager, admin), writing `catalog.edit`
  (manager, admin), the shop-wide settings `catalog.settings` (admin).

## Install into a host project (plug and play)
1. `modules/catalog/backend` on `PYTHONPATH` (the agent does this). Needs Django 5.2.
2. `INSTALLED_APPS += ["dsp_catalog.django_app"]`, then `python manage.py migrate`.
3. `path("api/catalog/", include("dsp_catalog.django_app.urls"))`.
4. Route rules in the host's guard (see `agent/config/auth_rules.py`): the module reads `request.dsp_user` for "who did it" (optional).
5. Frontend: `modules/catalog/frontend` (edit `ui.js` to point at your shadcn components): `<CatalogPage me={user} />`.

| Setting | Default | Meaning |
|---|---|---|
| `CATALOG_AUDIT_SINK` | none | dotted path of the audit function (see `modules/audit`) |

Shop settings kept in the database (changed on the Stock settings tab, admin only): low-stock level (20), allow selling below zero (off).

## Tests
`cd agent && python manage.py test dsp_catalog` and `python scripts/m0_check_catalog.py` (real agent, 40 simultaneous stock changes, screens).

## Known limits
- Variants (size, colour) are not built yet: a variant is a separate product for now.
- Prices are one selling price per product. Offers and customer prices arrive with the offers module.
- Import and export of the product list (CSV) is not built yet.
