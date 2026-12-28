# purchases API (mounted at /api/purchases/)

Money is paise in responses; in a request, `cost` and `paid` are rupee strings ("80", "49.50"), quantities are strings.

- `GET /` list: `?q=` (number, bill no., supplier), `?supplier=<id>`, `?from=&to=` (dates), `limit`, `offset` -> `{purchases, total}`
- `POST /` create: `{supplier_id?, bill_no?, date?, note?, paid?, method?, update_cost?, lines:[{product_id, qty, cost}]}` -> 201 `{purchase}`
- `GET /<id>/` one purchase with lines
- `POST /<id>/cancel/` `{reason}` (at least 3 letters) -> `{purchase}`; 409 `WOULD_GO_NEGATIVE` when the stock was already sold
- `GET /suppliers/` `?q=&due=1&active=all` -> `{suppliers, total, total_due_paise}`; `POST /suppliers/` `{name, phone?, gstin?, address?, note?}`
- `GET|PATCH /suppliers/<id>/` -> `{supplier, entries}`; PATCH may set `is_active`
- `POST /suppliers/<id>/payment/` `{amount_paise, method, note?}`; `POST /suppliers/<id>/adjust/` `{amount_paise (signed), note}` -> `{supplier, entries}`

Errors: `{ok:false, code, message}`. Codes include NEED_SUPPLIER, OVERPAID, BAD_QTY, BAD_COST, BAD_DATE, SUPPLIER_HIDDEN, PHONE_TAKEN, ALREADY_CANCELLED, FEATURE_LOCKED.

- `POST /production/` `{date?, note?, update_cost?, lines:[{product_id, qty, cost}]}` -> 201 `{purchase}` with `kind: "production"`, `due_paise: 0`. Cancel works the same as for a purchase.
- List and detail items carry `kind`.

## GST on purchases
`POST /api/purchases/` lines accept `tax_bp` (0-4000) and `hsn` (4-8 digits, default the product's). The body accepts `cost_includes_gst` (default true). Responses add `supplier_gstin`, `tax_paise` and per-line `hsn`, `tax_bp`, `tax_inclusive`, `tax_paise`.
