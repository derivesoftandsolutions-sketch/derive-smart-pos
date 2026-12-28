# Gift cards API (`/api/giftcards/`)

| Method and path | Permission | What |
|---|---|---|
| GET `settings/` | pos.use | `{allowed, enabled, validity_months}` |
| PATCH `settings/` | offers.manage | change `enabled`, `validity_months` |
| GET `lookup/?code=` | pos.use | one card by code (spaces/dashes ignored) |
| POST `cards/` | pos.use | sell a card: `{amount_paise, method: cash|upi|card, buyer_name?, buyer_phone?}` |
| GET `cards/?q=&state=` | offers.manage | list with `outstanding_paise` |
| GET `cards/<id>/` | offers.manage | card and entries |
| POST `cards/<id>/void/` | offers.manage | `{reason, refund_method?}` |
| POST `cards/<id>/adjust/` | offers.manage | `{amount_paise (+/-), note}` |
| POST `cards/<id>/extend/` | offers.manage | `{expires_on}` |

Amount limits: Rs.1 to Rs.1,00,000. States: active, empty, expired, void.
Errors: `FEATURE_LOCKED`, `GIFTCARDS_OFF`, `NOT_FOUND`, `BAD_AMOUNT`, `NOT_ENOUGH`, `BAD_STATE`.
