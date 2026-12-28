# sales API (mounted at /api/sales/)

`POST /api/sales/invoices/` (pos.use) `{"lines": [{"product_id", "qty": "2.5"}], "pay": "cash|upi|card", "discount": {"mode": "amount|percent", "value": "10"}?, "cash_given": "500"?, "customer_name"?, "customer_phone"?}`
-> `201 {"invoice": {...}}`. The same product twice is merged. Errors: `EMPTY_BILL`, `BAD_PRODUCT`, `PRODUCT_HIDDEN`, `BAD_QTY`, `BAD_PAYMENT`, `BAD_DISCOUNT`,
`DISCOUNT_NOT_ALLOWED` (403, needs `discounts.apply`), `CASH_SHORT`, `STOCK_SHORT` (409). On any error nothing is saved and no number is used.

`GET /api/sales/invoices/?q=&status=active|cancelled&from=YYYY-MM-DD&to=YYYY-MM-DD&limit=50&offset=0` -> `{"invoices": [...without lines], "total"}`. Newest first.
`GET /api/sales/invoices/<id>/` -> `{"invoice": {..., "lines": [...]}}`. A cashier gets 404 for someone else's bill.
`POST /api/sales/cancel/<id>/` (bills.cancel) `{"reason": "..."}` -> `{"invoice"}`. Errors: `BAD_REASON`, `ALREADY_CANCELLED` (409).

Invoice fields: id, number, status, created_at, cashier_name, subtotal_paise, discount_paise, tax_paise, total_paise, pay_method, cash_given_paise, change_paise,
customer_name, customer_phone, shop {name, address, place, gstin, phone, state_code, footer, terms, upi_id}, cancelled_at, cancelled_by, cancel_reason.
Line fields: name, code, hsn, unit, qty, qty_milli, price_paise, tax_bp, tax_inclusive, gross_paise, discount_paise, tax_paise, total_paise.
For people with `catalog.edit` also: line `cost_paise`, invoice `profit_paise` (before GST, known lines only) and `profit_unknown_lines`.

`GET /api/sales/settings/` (pos.use) -> `{"settings": {"invoice_prefix": "INV", "invoice_digits": 5, "next_number": "INV00001"}}`.
`PATCH /api/sales/settings/` (settings.manage) `{"invoice_prefix"?, "invoice_digits"?}`; prefix up to 6 letters or digits, digits 1 to 10, together at most 16 characters (GST).

### GET `summary/` (pos.use)
Dashboard numbers: `today` (total_paise, bills, tax_paise, discount_paise, cancelled, by_pay cash/upi/card, and `profit_paise` + `profit_unknown_lines` only with catalog.edit), `week` (7 days of total_paise), `best_sellers` (top 5 today), `recent` (last 5 bills). Cancelled bills are never counted in sales. People without `reports.view` see only their own bills.

### Udhaar (credit) bills
`POST invoices/` with `pay: "credit"`, `customer_id`, and optional `paid_now` (rupees the customer pays now). The rest of the total goes on the customer's account (`credit_paise`; `paid_paise` is the part paid now). A bill paid in full is not udhaar (`400 BAD_PAYMENT`). Errors: `409 CREDIT_LIMIT`, `400 BAD_CUSTOMER`, `409 CUSTOMER_HIDDEN`, `403 FEATURE_LOCKED` (plan), `403 CREDIT_NOT_ALLOWED` (needs `customers.use`). The bill carries `customer_id`, `credit_paise`, `paid_paise`, and the customer's name and phone as they were. Cancelling the bill takes the udhaar off the account. Sold and profit still count on the day of the bill; `by_pay.credit` shows how much of the day's sales was on udhaar.
