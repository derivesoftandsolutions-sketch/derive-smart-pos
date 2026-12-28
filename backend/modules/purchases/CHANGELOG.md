# Changelog

## 0.1.0
- Suppliers with a never-edited account, purchases that add stock and update cost price, supplier payments and corrections, cancelling a purchase.

## 0.2.0
- `kind`: `purchase` (bought from a supplier) or `production` (made in the shop, for manufacturers). Production has its own numbers (PRD-0001), no supplier and no payment, and sets the product's production cost. `POST /production/`, `GET /?kind=`.
- Stock reason `production` added to the catalog.

## 0.3.0
- Per-line GST % and HSN, supplier GSTIN snapshot, "cost includes GST" switch. Product cost is kept before GST. Production stays at 0 GST. Migration 0003.
