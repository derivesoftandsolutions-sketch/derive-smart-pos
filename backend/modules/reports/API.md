# reports API (`/api/reports/`, needs reports.view)

| Call | What |
|---|---|
| GET `ledger/?from=YYYY-MM-DD&to=YYYY-MM-DD&group=day|product|cashier|counter|payment` | `{from, to, group, rows, totals, by_pay}`. Day rows: date, bills, cancelled, discount_paise, tax_paise, total_paise. Product rows: name, code, qty_milli, total_paise. Counter rows: like cashier rows but with counter_id. Payment rows: method, name, bills, total_paise, share_bp. Cashier rows: cashier_id, name, bills, cancelled, discount_paise, tax_paise, cash_paise, upi_paise, card_paise, credit_paise, total_paise. With catalog.edit every row and `totals` also get profit_paise and unknown_lines. |
| GET `ledger.csv?...same...` | the same rows as a CSV file download |
| GET `day-end/?date=YYYY-MM-DD` | One day's closing sheet: `{date, bills, cancelled, sales_paise, discount_paise, tax_paise, by_pay, returns, net_sales_paise, shifts}`. `shifts` (only when the shifts module is installed) = `{rows, open, short_paise, extra_paise, expected_paise, counted_paise}` for shifts opened that day. With catalog.edit also `profit_paise`, `expenses_paise`. Bad or missing date means today. |
| GET `day-end.csv?date=...` | the same sheet as a CSV download |

`403 FEATURE_LOCKED` when the plan does not include reports.

## `targets` block
`{"items":[{key,name,amount_paise,achieved_paise,short_paise,covered}],"total_paise","achieved_paise","left_paise"}`. Absent when no targets are ticked.
| GET `stock/?low=1` | `{rows, totals}`. Row: name, code, category, unit, stock_milli, reorder_milli, low; with catalog.edit also cost_paise, value_paise. Totals: items, low; with catalog.edit also value_paise, no_cost. `stock.csv` |
| GET `purchases/?from&to&group=day|supplier|item` | `{from, to, group, rows, totals{count,total_paise,paid_paise,due_paise}}`. Cancelled purchases are left out. `purchases.csv` |
| GET `expenses/?from&to` | `{from, to, rows, totals}`. Row (newest day first): date, fixed_paise, unit_paise, total_paise, sales_paise. Totals add `items` (label, amount_paise). `expenses.csv` |

| GET `reorder/` | Low items grouped by the supplier they were last bought from: `{groups:[{supplier, rows:[{name, unit, stock_milli, suggest_milli, sold_30d_milli, (cost_paise, estimate_paise)}], estimate_paise}], totals}`. Suggested = enough to reach double the alert level, rounded up to whole units. Costs only with catalog.edit. |
| GET `reorder.csv` | the same list as a CSV download |

Reorder groups also carry `supplier_id` and each row `product_id`, so a purchase can be started from the list.
