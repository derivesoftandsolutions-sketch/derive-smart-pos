# expenses changelog

## 0.1.0
- Monthly expense sheets with fixed fields, own-named extra expenses, per-unit electricity by category, carry-forward to later months, audit. Migration 0001.

## Daily targets
- Sheet gains `targets: [{source, name, amount_paise}]`. `source` is a fixed key (`rent`...), `custom:<name>` (an expense already in the sheet) or `own` (a target with its own name and monthly amount, e.g. Shop loan). Max 20, no duplicates.
- `resolve_targets(sheet)` returns `[{key, name, monthly_paise}]`.
