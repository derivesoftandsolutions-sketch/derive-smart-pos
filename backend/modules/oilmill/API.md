# Oil mill API (mounted at /api/oilmill/)
- GET/PATCH `settings/` -> `{allowed, enabled, loose_sale}`; PATCH takes booleans `enabled`, `loose_sale`. GET needs `pos.use` (the till reads it), PATCH `oilmill.manage`.
- GET `batches/?q=&state=&limit=&offset=` -> `{total, items}`
- POST `batches/` `{seed_product_id, oil_product_id, cake_product_id?, vendor_name, seed_milli, seed_cost_paise, oil_milli, cake_milli, cake_rate_paise, note}` -> 201 `{batch}`
- GET `batches/<id>/`; POST `batches/<id>/cancel/`
Errors: `{ok:false, code, message}`: FEATURE_LOCKED 403, OFF 409, LOOSE_OFF 409, WOULD_GO_NEGATIVE 409, BAD_* 400.
