# Shifts API (mounted at /api/shifts/)

| Call | What |
|---|---|
| GET `current/` | my open shift with live `figures` and `expected_paise`, or `{shift: null}` |
| POST `open/` `{opening_paise}` | start a shift (409 ALREADY_OPEN if one is open) |
| POST `move/` `{kind: in\|out, amount_paise, reason}` | cash put into / taken out of the drawer (409 NO_SHIFT) |
| POST `close/` `{counted_paise, note}` | close it; `note` is needed when the difference is over the allowed amount |
| GET `shifts/?status=&user=&limit=&offset=` | shifts, newest first; `user` only for reports.view |
| GET `shifts/<id>/` | one shift with figures and moves |
| GET/PATCH `settings/` | `{note_over_paise}` (0 to 10000) |

`difference_paise` = counted - expected: negative is short, positive is extra. `verdict` is exact / short / extra.
