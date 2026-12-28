# Licence API (`/api/licence/`)
`GET status/` (any signed-in user): mode (none, active, grace, expired, suspended, unplanned, invalid), plan, features, valid_until, days_left, unread.
`POST tick/` (any signed-in user): syncs only if due; never fails.
`POST activate/` `{key}` and `POST sync/` need `settings.manage`.
`GET notices/`, `POST notices/<id>/read/` (any signed-in user).
Errors: `BAD_KEY`, `NOT_SET_UP`, `OFFLINE` 503, `IN_USE` 409, `BAD_LICENCE`, `OTHER_SHOP`.
