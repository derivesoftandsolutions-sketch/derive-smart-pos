# expenses API (`/api/expenses/`, needs reports.view)

| Call | What |
|---|---|
| GET `?month=YYYY-MM` | `{month, sheet, source_month, saved}`. `sheet` is the one that applies to that month: its own (`saved` true) or the latest earlier one carried forward (`source_month`). Month defaults to this month. |
| PUT `{month, sheet}` | saves that month. `sheet`: `rent, electricity, labor, transport, water` (paise), `custom: [{name, amount_paise}]`, `unit_rates: [{category_id, name, rate_paise}]`. `400` with `BAD_AMOUNT`, `BAD_NAME`, `DUPLICATE`, `BAD_UNIT`, `BAD_MONTH` or `BAD_SHEET`. |

## Targets in the sheet
`PUT /api/expenses/` accepts `sheet.targets` as a list of `{"source": "rent" | "custom:<name>" | "own", "name": "...", "amount_paise": n}`. `name`/`amount_paise` are required only for `own`.
