# customers changelog

## 0.1.0
- Customers, udhaar account with never-edited entries, payments, manager corrections, credit limit, hide, audit, plan lock. Migration 0001.

## Store credit
- Store credit is the customer's advance balance (a negative `balance_paise`). It is added by "Receive payment" for more than is owed, or by a return refunded "to store credit".
- `service.use_advance(customer_id, amount)` locks the customer and refuses (`NO_CREDIT`, 409) when the advance is less than the amount.
- New statement kinds: `wallet_use`, `wallet_back`, `return_cred`.
