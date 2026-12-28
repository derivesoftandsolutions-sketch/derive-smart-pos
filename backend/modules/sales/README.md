# sales

Makes, finds and cancels bills (invoices). One transaction per bill: the invoice number, the bill and the stock change succeed or fail together.
The server works out every price, tax and total itself from the product records (the screen only previews); the maths is in `core/billing.py`
and is repeated on the screen in `frontend/src/lib/billing.ts` (same numbers in both tests).

- A bill keeps a copy of each line's price, tax and purchase price AS THEY WERE, and a copy of the shop details, so edits later never change old bills or old profit.
- Bills are never edited or deleted. Cancelling needs a reason and puts the stock back (`sale_cancel` movement).
- Profit per bill is worked out before GST from the purchase price copied on each line. Lines with no purchase price are counted as "unknown", not as zero.
- A cashier sees only their own bills; people with `reports.view` see all. Purchase price and profit are shown only to people with `catalog.edit`.

Needs the `catalog` and `store` modules. Plug in: add `dsp_sales.django_app` to INSTALLED_APPS, set `SALES_AUDIT_SINK`, mount `path("api/sales/", include("dsp_sales.django_app.urls"))`,
add the route lines from `config/auth_rules.py` (`/api/sales/cancel` needs `bills.cancel`, settings `settings.manage`, the rest `pos.use`).

## Customer on any bill
`customer_id` may be sent on any bill, not only udhaar: the bill keeps the customer's name, mobile and email as they were (`customer_*`) and links to the customer (needs plan feature `customers` and `customers.use`). A cash bill adds nothing to the customer's account. The invoice list search `q` matches bill number, customer name, mobile or email (also for customers linked by id).
