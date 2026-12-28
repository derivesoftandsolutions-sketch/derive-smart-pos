# reports

The ledger: sales and profit per day or per product for any period (default last 30 days, at most one year), with a CSV download. A plan feature (key `reports`): when the plan does not include it, every call returns `403 FEATURE_LOCKED` and the screen shows a locked card.

- Cancelled bills are never counted; they appear only as a count per day.
- Profit is before GST and uses the purchase price copied onto each bill line (`dsp_sales.service.line_profit`). Lines without a purchase price are counted as "unknown", never as zero profit.
- Profit columns are only sent to people with `catalog.edit`. The CSV has the same columns as the screen.
- CSV cells that start with `= + - @` are prefixed with `'` so a spreadsheet never runs an item name as a formula.
- Dates are the shop's own days (`DSP_TIME_ZONE`).

Needs the `sales` module. Plug in: add `dsp_reports.django_app` to INSTALLED_APPS, set `REPORTS_FEATURE_CHECK` (dotted path to `allowed(key)`), mount `path("api/reports/", include("dsp_reports.django_app.urls"))`, add the route line `/api/reports` needs `reports.view`. No database tables.

## Profit after expenses (0.2.0)
For people who may see profit, the ledger also returns `expenses` (items, total, purchase price) and `totals.net_profit_paise` when the plan has `expenses`. Monthly amounts are spread evenly over the days of their month (a week costs 7 days of it, whatever the days with or without sales); per-unit electricity is charge times quantity sold from that category, using the sheet of the month of the sale. A product's category is read at the time you look, so moving a product to another category moves its past per-unit cost with it. Per-day and per-product rows show profit before expenses; the expenses sit in the totals. Needs the `expenses` module.
