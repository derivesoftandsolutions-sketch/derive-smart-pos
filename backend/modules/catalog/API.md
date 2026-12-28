# catalog: endpoints (mounted at `/api/catalog/`)

Money is `price_paise` (integer) in answers; a request sends `price` as text or whole number in rupees ("49.50"). Quantities are text ("2.5").
Errors: `{"ok": false, "code", "message"}` with 400 (bad input), 404, 409 (taken, would go below zero).

## GET settings/  (`catalog.view`)  PATCH settings/  (`catalog.settings`)
`{"settings": {"low_stock_default": 20, "allow_negative_stock": false}, "units": {"kg": 3, ...}}` (the units are the active ones from the masters module).
PATCH any of `{"low_stock_default": 20, "allow_negative_stock": false}`.

## GET categories/  (`catalog.view`)  POST categories/  (`catalog.edit`)
POST `{"name"}` → `201 {category}`; `409 NAME_TAKEN` (ignores case). PATCH `categories/<id>/` `{"name"?, "is_active"?}`.

## GET products/  (`catalog.view`)
`?q=` (name, code, barcode contains) `&barcode=` (exact) `&category=<id>|none` `&active=1|0|all` (default 1) `&low=1` `&limit=50` (max 200) `&offset=0`
→ `{"products": [{id, code, barcode, name, category_id, category_name, brand_id, brand_name, unit, unit_decimals, price_paise, tax_inclusive, tax_id, tax_name, gst_rate_bp, gst_rate, hsn, track_stock, stock, stock_milli, reorder, low_stock, out_of_stock, is_active}], "total"}`.

## POST products/  (`catalog.edit`)
`{"name", "price", "tax_id"?, "brand_id"?, "unit"?, "code"?, "barcode"?, "category_id"?, "hsn"?, "tax_inclusive"?, "track_stock"?, "reorder"?, "stock"?, "auto_barcode"?}` → `201 {product}`. `auto_barcode: true` (and no barcode) assigns the next scan code.

`POST /api/catalog/products/<id>/barcode/` → `201 {product}` gives the product a new scan code; `409 CODE_EXISTS` if it already has one. The shop setting `barcode_prefix` (default `P`) sets the letters in front. A scan lookup (`?barcode=`) matches the barcode or the item code.
`stock` is the opening stock (recorded as the first movement). `409 CODE_TAKEN`.

## GET products/<id>/  (`catalog.view`)  PATCH products/<id>/  (`catalog.edit`)
PATCH any field above except `stock`. `400 UNIT_LOCKED` when changing the unit while stock is not zero. A price change is audited as `product.price_changed`.

## POST products/<id>/stock/  (`catalog.edit`)
`{"change": "-3", "reason": "purchase|return|damage|correction", "note"?}` → `201 {movement, product}`. `409 WOULD_GO_NEGATIVE`, `400 NOT_TRACKED`.

## GET products/<id>/movements/  (`catalog.view`)  `?limit=50`
`{"movements": [{id, change, balance, reason, note, by, at}]}` newest first.

## Linked to the masters module
`brand_id`, `tax_id` and `unit` are chosen from `/api/masters/` (brands, tax rates, units). Empty `brand_id` or `tax_id` clears it (no tax = 0%).
A hidden brand, tax rate or unit cannot be chosen for a product, but a product that already has one keeps it. `gst_rate_bp` is the rate in
basis points (500 = 5%); `gst_rate` is the same as text ("5", "2.5"). List filter: `?brand=<id>` or `?brand=none` (like `?category=`).
Errors: `BAD_BRAND`, `BAD_TAX`, `BAD_UNIT` (400).


## Pictures
`POST /api/catalog/products/<id>/images/` multipart field `file` (JPG, PNG or WEBP, up to 5 MB) → `201 {product}`. The first picture is primary. Errors: `BAD_IMAGE`, `TOO_BIG`, `NO_FILE`, `IMAGE_LIMIT` (409, three already).
`PATCH /api/catalog/images/<id>/` `{"primary": true}` → `{product}`. `DELETE /api/catalog/images/<id>/` → `{product}` (the next picture becomes primary if the primary was removed).
`GET /api/catalog/images/<id>/file/` (1200 px) and `.../thumb/` (240 px) return the WEBP. A product has `images: [{id, is_primary, url, thumb_url}]` (primary first) and `image_url` (the primary thumbnail).

## Item codes
Settings (`GET/PATCH settings/`, admin): `item_code_auto` (bool, default true), `item_code_prefix` (up to 6 letters or digits, default `ITM`), `item_code_digits` (1 to 8, default 4); read-only `next_item_code`. Creating a product with no `code` while automatic is on gives it the next code (`RS0001`, `RS0002`). Codes already used by an item code or barcode are skipped.


## Purchase price, selling price and MRP
Create and edit accept `"cost"` (purchase price) and `"mrp"` as rupee text (`"70.50"`); `""` or `null` clears them. `price` above `mrp` is refused with `400 PRICE_ABOVE_MRP`. Selling below the purchase price is allowed (clearance); the screen warns.
A product returns `mrp_paise`, `discount_bp` (basis points below the MRP, 1000 = 10%), and, for users who may edit products, `cost_paise` and `margin_paise`. A cashier sees `null` for those two.
