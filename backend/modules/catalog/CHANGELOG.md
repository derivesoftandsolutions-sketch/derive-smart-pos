# catalog changelog

## 0.6.0
- Stock reasons `sale` and `sale_cancel` for the sales module (`adjust_stock(..., system=True)`); they cannot be chosen by hand.

## 0.5.0
- Purchase price (`cost`) and MRP (`mrp`) on products, both optional (empty = not entered). The selling price cannot be above the MRP (`PRICE_ABOVE_MRP`). Products return `cost_paise`, `mrp_paise`, `margin_paise` (selling minus purchase) and `discount_bp` (how far below MRP). A cost, MRP or price change is audited as `product.price_changed`. Migration 0004.
- Purchase price and margin are returned only to people with `catalog.edit`; a cashier gets `null` for both.

## 0.4.0
- Product pictures: up to 3 per product, one primary. `POST products/<id>/images/` (multipart `file`, JPG/PNG/WEBP, 5 MB), `PATCH images/<id>/ {"primary": true}`, `DELETE images/<id>/`, `GET images/<id>/file|thumb/`. Pictures are re-saved as WEBP (1200 px and 240 px) under `CATALOG_MEDIA_ROOT` (default `data/media`). Products return `images` and `image_url`. Needs Pillow. Migration 0003.
- Automatic item codes: new products with no code get the next one (settings `item_code_auto` on, `item_code_prefix` default ITM, `item_code_digits` 4, e.g. RS0001, RS0002). `GET settings/` also returns `next_item_code`. A typed code is kept; taken codes are skipped.

## 0.3.0
- Scan codes: `auto_barcode: true` on create gives the product the next code (prefix + 8 digits, e.g. P00000001); `POST products/<id>/barcode/` makes one for an existing product (409 if it has one). New setting `barcode_prefix` (default P, up to 6 letters/digits). `?barcode=` now matches the barcode or the item code.

## 0.2.0
- Products link to the masters module: brand, tax rate (replaces the plain GST percent, migration 0002 converts old products) and unit (now read from the masters). Product list can filter by brand. Needs `dsp_masters`.

## 0.1.0
- Categories, products (price in paise, GST rate, HSN, units with decimals, barcode and item code), stock with an append-only history,
  low-stock levels (per product and shop-wide), "sell below zero" switch (off), audit of every change.
- Screens: Products (search, category, low stock, add, edit, stock, hide), Categories, Stock settings; cashiers get a read-only list.

## 0.7.0
- Item code prefix can come from the shop code (`CATALOG_SHARED_PREFIX`). `GET settings` adds `item_code_prefix_shared`; a different `item_code_prefix` is then refused (`BAD_SETTING`).
