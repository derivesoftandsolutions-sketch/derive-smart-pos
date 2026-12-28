| Call | Does |
|---|---|
| GET `settings/` | `{enabled, allowed, earn_per_100, point_value_paise, min_redeem, max_redeem_bp}` |
| PATCH `settings/` | change any of them (`enabled` true/false, the rest whole numbers) |
| GET `customers/<id>/` | `{balance, entries:[{id, kind, points, ref, note, by, at}]}` |
| POST `customers/<id>/adjust/` | `{points, note}`: add (+) or remove (-) points, with a reason |

Sales: `POST invoices/` accepts `customer_id` and `redeem_points`; the saved bill has `loyalty: {earned, redeemed, discount_paise, balance}`.
Errors: `LOYALTY_OFF`, `NO_CUSTOMER`, `NOT_ENOUGH_POINTS`, `POINTS_TOO_FEW`, `POINTS_TOO_MANY`, `WOULD_GO_NEGATIVE`.
