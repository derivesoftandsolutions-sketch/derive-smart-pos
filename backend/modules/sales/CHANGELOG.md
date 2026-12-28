# sales changelog

## 0.1.0
- Bills with server-side maths, numbering, stock down in the same transaction, cancel with reason, own-bills-only for cashiers, profit per bill, numbering settings, audit.

## 0.2.0
- Bill number prefix can come from the shop code (`SALES_SHARED_PREFIX`). `GET settings` adds `invoice_prefix_shared`; a different `invoice_prefix` is then refused.

## 0.3.0
- `GET summary/` for the dashboard (today, 7 days, best sellers, recent bills, profit for those who may see it).

## 0.4.0
- Pay method `credit` (udhaar) with `customer_id` and part-payment `paid_now`; credit limit check; cancel reverses it. Invoice fields `customer_id`, `credit_paise`. Needs the `customers` module. Migration 0002.

## Offers
- Bills apply the shop's offers and an optional `coupon`, and keep `offer_discount_paise`, `offers` and `coupon_code`. `bill_totals(lines, discount, offers)` takes each line's offer first, then shares the bill discount over what is left.
- A cashier may type a discount up to the shop's cashier limit (offers module); a coupon and a typed discount cannot be combined.

## 0.3.0
- Bills remember the counter they were made on (`counter_id`, `counter_name`) through the optional `SALES_COUNTER` host provider `fn(request) -> (id, name) | None`. Older bills stay blank.

## Pay with store credit
- New pay method `wallet`: the whole bill is paid from the customer's advance (`customer_id` required; `NO_CREDIT` when short). Cancelling gives the credit back. It is not cash: day-end shows it as "Store credit", the shift's cash is untouched.
