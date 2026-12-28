# GST API (mount at `/api/gst/`)

| Call | Who | What |
|---|---|---|
| `GET settings/` | pos.use | `{allowed, enabled, b2cl_limit_paise, filing}` |
| `PATCH settings/` | settings.manage | any of `enabled` (bool), `filing` (`monthly`/`quarterly`), `b2cl_limit_paise` (int, paise) |
| `GET report/?from=YYYY-MM-DD&to=YYYY-MM-DD` | reports.view | every table below, `by_rate`, `sales`, `returns`, `net`, `gstr3b`, `checks`, `counts`, `period`, `shop`. At most about a year (400 days). |
| `GET export/?table=…&from=&to=` | reports.view | CSV: `b2b`, `b2cl`, `b2cs`, `cdnr`, `cdnur`, `hsn`, `summary` (rupees, two decimals) |

Errors: `{ok:false, code, message}` with `BAD_DATE`, `BAD_TABLE`, `BAD_VALUE`, `FEATURE_LOCKED` (403). Money in paise, quantities in milli-units, rates in basis points.

## Sending bills to the CA
| Call | Who | What |
|---|---|---|
| `GET ca/config/` · `PATCH ca/config/` | settings.manage | `{on, name, email, phone, day (1-28), auto, copy_me, email_ready}` |
| `GET ca/` | reports.view | the reminder: `{state, period{from,to,key,label}, due, days_left, sent_at, error, wa_url, has_email, email_ready}`. May send by itself when `auto` is on and the day has come. |
| `POST ca/send/` | reports.view | zip the due period and email it |
| `POST ca/mark-sent/` | reports.view | "I sent it myself" |
| `GET ca/zip/` (`?from=&to=` for any period) | reports.view | the zip |
Errors: `NEED_CONTACT`, `NEED_EMAIL`, `BAD_EMAIL`, `BAD_PHONE`, `BAD_DAY`, `NO_EMAIL_SETUP` (409), `TOO_BIG` (413), `SEND_FAILED` (502).

## Input tax credit
`GET /api/gst/report/` adds `itc` (`rows`, `total`, `tax_paise`, `blocked_tax_paise`, `blocked`) and `gstr3b.itc`, `itc_paise`, `net_payable_paise`. CSV: `/api/gst/export/?table=itc`.
