# Oil mill API (mounted at /api/oilmill/)
- GET/PATCH `settings/` -> `{allowed, enabled, loose_sale}`; PATCH takes booleans `enabled`, `loose_sale`. GET needs `pos.use` (the till reads it), PATCH `oilmill.manage`.
- GET `batches/?q=&state=&limit=&offset=` -> `{total, items}`
- POST `batches/` `{seed_product_id, oil_product_id, cake_product_id?, vendor_name, seed_milli, seed_cost_paise, oil_milli, cake_milli, cake_rate_paise, note}` -> 201 `{batch}`
- GET `batches/<id>/`; POST `batches/<id>/cancel/`
Errors: `{ok:false, code, message}`: FEATURE_LOCKED 403, OFF 409, LOOSE_OFF 409, WOULD_GO_NEGATIVE 409, BAD_* 400.

## Step 2
- GET/POST `materials/` (`?q=&low=1&hidden=1`), PATCH `materials/<id>/`, POST `materials/<id>/receive/` `{qty, unit_cost_paise?, note}`, POST `.../adjust/` `{delta, note}`, GET `.../moves/`, GET `materials/alerts/`
- GET/POST `variants/`, PATCH `variants/<id>/` (`label, size_milli, packing_paise, labour_paise, electricity_paise, other_paise, margin_bp, material_id, is_active`)
- GET/POST `fills/` `{variant_id, packs, batch_id?}`, POST `fills/<id>/cancel/`

## Step 3
- GET/POST `rates/` `{seed_product_id, rate_paise, service_product_id?}`, PATCH `rates/<id>/` (`rate_paise, service_product_id, is_active`)
- GET/POST `jobs/` (`?state=open|received|pressed|delivered|cancelled&q=`) `{customer_name, customer_phone, seed_product_id, seed_milli, note}`; POST `jobs/<id>/press/` `{oil_milli, cake_milli}`, `.../deliver/` `{bill_ref?}`, `.../cancel/`

## Step 4
- GET/POST `board/` `{product_id, price_paise}`, GET `board/<product>/history/` (till may read `board/`)
- POST `loose/quote/` `{product_id, qty_milli | amount_paise}` -> `{qty_milli, total_paise, price_paise}`; LOOSE_OFF 409 when the switch is off
- GET `report/?from=YYYY-MM-DD&to=YYYY-MM-DD`
