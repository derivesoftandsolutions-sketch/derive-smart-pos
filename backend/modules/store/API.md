# store API (mounted at /api/store/)

`GET /api/store/` -> `{"store": {name, address, city, state_code, state_name, pincode, phone, email, gstin, upi_id, footer, terms, complete}}`.
`complete` is true when name, address and state are set (enough for a proper bill header). An unsaved shop returns empty text.

`PATCH /api/store/` any of the fields above (only those sent change) -> `{"ok": true, "store": {...}}`. Errors (400): `BAD_GSTIN`, `GSTIN_STATE`,
`BAD_PINCODE`, `BAD_PHONE`, `BAD_EMAIL`, `BAD_UPI`, `BAD_STATE`, `TOO_LONG`, `BAD_TEXT`. Limits: name 80, address 300, terms 2000, footer 200.

`GET /api/store/states/` -> `{"states": [{"code": "27", "name": "Maharashtra"}, ...]}` (GST state codes).

Every change is audited as `store.updated` (the long terms text is not copied into the log, only that it changed).

## Billing-screen options
`GET /api/store/pos-options/` (needs `pos.use`) -> `{"options": {"pos_scan": {"allowed": true, "enabled": true}, "pos_image_view": {...}}}`.
`allowed` is the plan's answer (the host's `STORE_FEATURE_CHECK`, later the licence); `enabled` is allowed AND switched on by the shop. A locked option is shown, off and cannot be switched on.
`PATCH /api/store/pos-options/` `{"pos_scan": false}` (needs `settings.manage`) -> `{"ok": true, "options": {...}}`. Errors: `BAD_OPTION`, `BAD_VALUE`, `FEATURE_LOCKED` (403, turning on what the plan does not include).
Changes are audited as `store.pos_options_changed`. `dsp_store/features.py` lists the two switches for the feature registry.

### Shop code
`PATCH /api/store/` accepts `code_prefix` (2 to 6 letters, stored upper case). GET returns it too. Catalog and sales read it through the host hooks `CATALOG_SHARED_PREFIX` / `SALES_SHARED_PREFIX`.
