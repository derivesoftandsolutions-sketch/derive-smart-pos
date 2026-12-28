# Returns API (mounted at /api/returns/)

| Call | Who | What |
|---|---|---|
| GET `lookup/?number=INV00012` | pos.use | the bill with `left` per line, `can_return`, `blocked_reason`, and its earlier credit notes. 404 if no such bill |
| POST `returns/` | bills.cancel | `{invoice_id, reason, refund_method: cash\|upi\|card, items: [{line_id, qty, restock?}]}` -> 201 `{return}` |
| GET `returns/?q=&invoice=&limit=&offset=` | pos.use | credit notes, newest first |
| GET `returns/<id>/` | pos.use | one credit note with lines |
| GET/PATCH `settings/` | pos.use / settings.manage | `{return_days}` |

Errors (`code`): BAD_REASON, BAD_METHOD, NEED_METHOD (money is due back but no method), NO_ITEMS, BAD_ITEM, BAD_QTY, TOO_MANY (409), CANCELLED (409), TOO_OLD (409), BAD_SETTING.
`refund_paise` is paid out; `dues_paise` is taken off the customer's udhaar.

## Bills paid with store credit or a gift card
A return returns the prepaid share in proportion: `wallet_back_paise` goes to the customer's store credit, `gift_back_paise` to the gift card. `refund_paise` is money handed back only. total = dues + refund + wallet_back + gift_back.
