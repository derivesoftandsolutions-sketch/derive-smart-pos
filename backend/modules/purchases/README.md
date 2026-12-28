# purchases

Stock bought from suppliers, and the supplier account (what the shop owes).

- A purchase has a number (`PUR-0001`, continuous), an optional supplier, the supplier's own bill number, a date (not in the future), lines (product, quantity, cost per unit) and an amount paid now with how it was paid.
- Saving adds each line's stock through the catalog (stock reason `purchase`, so it shows in the product's stock history) and, unless told not to (`update_cost: false`), sets the product's cost price to the new cost. Profit in the ledger uses that cost.
- The part not paid is owed to the supplier, so a supplier is required unless the purchase is paid in full. A purchase and its stock, cost and supplier entries are saved together or not at all.
- The supplier account is a list of entries that are never edited or deleted: `purchase` (+), `purchase_cancel` (-), `payment` (-, cash/UPI/card/bank), `adjust` (+ or -, a correction with a written reason). `balance_paise` on the supplier always equals their sum; only `service.post_entry` changes it, under a row lock. Positive = the shop owes the supplier.
- Cancelling takes the stock back out (refused when that stock has already been sold) and reverses the account; what was already paid stays as the supplier's advance. The cost price is not changed back.
- Suppliers are hidden, never deleted; a hidden supplier cannot be chosen for a new purchase.
- Plan feature `purchases`: when locked every call returns `403 FEATURE_LOCKED`. Permission `purchases.manage` (manager and admin) for everything.

Depends on: catalog. Plug in: add `dsp_purchases.django_app` to INSTALLED_APPS, set `PURCHASES_AUDIT_SINK` and `PURCHASES_FEATURE_CHECK`, mount `path("api/purchases/", include("dsp_purchases.django_app.urls"))`, add the route line from `config/auth_rules.py`, add `purchases.manage` to the manager's permissions.

Production (manufacturers): `POST /api/purchases/production/` records goods the shop made. Same lines (product, quantity, cost) but the cost is the production cost; no supplier, no payment, numbers PRD-0001. Stock reason `production`.
