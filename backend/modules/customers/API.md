# customers API (`/api/customers/`)

| Call | Who | What |
|---|---|---|
| GET `?q=&due=1&active=all&limit=&offset=` | customers.use | `{customers, total, total_due_paise}`; `total_due_paise` is what everybody owes (ignores the search); `due=1` lists only customers who owe, most owed first |
| POST `` | customers.use | add `{name, phone?, address?, note?, credit_limit_paise?}`; `409 DUPLICATE_PHONE` |
| GET `<id>/` | customers.use | `{customer, entries}` (the latest 100 entries) |
| PATCH `<id>/` | customers.manage | change name, phone, address, note, credit_limit_paise, is_active |
| POST `payment/<id>/` | customers.use | `{amount_paise, method: cash/upi/card, note?}` → `{customer, entries}` |
| POST `adjust/<id>/` | customers.manage | `{amount_paise (signed), note (3+ letters)}` |

Errors: `400 BAD_NAME / BAD_PHONE / BAD_AMOUNT / BAD_METHOD / BAD_REASON`, `404 NOT_FOUND`, `403 FEATURE_LOCKED`.
