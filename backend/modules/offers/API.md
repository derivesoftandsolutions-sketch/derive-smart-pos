# offers API (mounted at /api/offers/)

- `GET /` offers (with `status`: running, scheduled, expired, off); `POST /` create `{name, kind: percent|amount|bxgy, percent?, amount_paise?, buy_qty?, free_qty?, scope: all|category|product, scope_ids?, starts_on?, ends_on?}`; `PATCH /<id>/` same fields plus `is_active`
- `GET /coupons/`; `POST /coupons/` `{code, kind: percent|amount, percent?, amount_paise?, max_discount_paise?, min_bill_paise?, usage_limit?, starts_on?, ends_on?}`; `PATCH /coupons/<id>/`
- `GET /settings/` (pos.use) -> `{cashier_max_percent, cashier_max_bp, enabled}`; `PATCH /settings/` `{cashier_max_percent}`
- `POST /preview/` (pos.use) `{lines:[{product_id, qty}], coupon?}` -> `{line_discounts, by_product, applied:[{id,name,amount_paise}], offers_paise, coupon:{code,discount_paise}|null, coupon_error}`

- Gifts (free item for buying chosen products or categories): `GET /gifts/`; `POST /gifts/` `{name, scope: product|category, scope_ids, buy_qty (units for one gift), stock? (empty = not counted), starts_on?, ends_on?}`; `PATCH /gifts/<id>/` same plus `is_active`; `DELETE /gifts/<id>/` (really deletes, picture too)
- `POST /gifts/<id>/image/` multipart `file` (JPG/PNG/WEBP, 5 MB); `DELETE /gifts/<id>/image/`; `GET /gift-images/<id>/file|thumb/` (pos.use) serves the WEBP
- `POST /preview/` also returns `gifts: [{id, name, qty, thumb_url}]`; a saved invoice carries `gifts: [{id, name, qty}]` (names kept if the gift is deleted later). Cancelling the bill puts gift stock back.

Sales: `POST /api/sales/invoices/` accepts `coupon`. Errors: BAD_COUPON (409), COUPON_AND_DISCOUNT, DISCOUNT_LIMIT (403), DISCOUNT_NOT_ALLOWED (403).
