# counters API (mounted at /api/counters/)

Owner (`counters.manage`):
- `GET /` -> `{counters:[{id, number, name, daily, is_active, status, device, paired_at, paired_until, last_seen_at, cashier, last_cashier, bills_today, sold_today_paise, last_bill_at, link_open}], settings:{require_link, base_url, limit, used}, addresses:[...]}`
- `POST /` `{name, daily}` -> `{counter, token}` (the token is shown once; the link is `<address>/connect/<token>`). 402 `PLAN_LIMIT` when the plan's counters are all in use; 409 `NAME_TAKEN`.
- `PATCH /<id>/` `{name?, daily?, is_active?}`; `DELETE /<id>/`
- `POST /<id>/link/` new link (the old link and the old device stop working) -> `{counter, token}`; `POST /<id>/unpair/` disconnect
- `GET /settings/`, `PATCH /settings/` `{require_link?, base_url?}`

Device side (no sign-in):
- `POST /claim/` `{token}` pairs this device and sets the `dsp_device` cookie. Errors: 404 `LINK_INVALID`, 410 `LINK_EXPIRED`, 409 `LINK_USED`, 403 `COUNTER_OFF`.
- `GET /device/` -> `{counter:{number,name,daily}|null, why: none|expired|off, require_link}`

Signed in (`pos.use` / any): `POST /heartbeat/` -> `{counter|null}`; `POST /sign-off/`.

Accounts: `POST /api/accounts/login/` answers 403 `DEVICE_NOT_ALLOWED` for a cashier on an unconnected device while the rule is on.

`POST /` and `POST /<id>/link/` accept `base` (the address the link is made with, kept as `link_base`). Settings add `use_name`, `host_name` (3-30 letters, digits, dashes) and read-only `name_service: {running, name, error}`.
