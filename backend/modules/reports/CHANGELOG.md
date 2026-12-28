# reports changelog

## 0.1.0
- Ledger by day and by product, CSV export, plan lock, profit only for those who may see purchase prices.

## 0.2.0
- Profit after expenses: `expenses` block and `totals.net_profit_paise` in the ledger.

## Targets progress
- Ledger response gains `targets` (with profit and expenses allowed): per-day share of each target (monthly / days of month), profit allocated in listed order; items give `achieved_paise`, `short_paise`, `covered`; plus `total_paise`, `achieved_paise`, `left_paise`.

## Sales and cost totals
- Ledger totals (and rows) gain `sales_paise` (sales before GST) and `cost_paise` (what the goods cost: purchase price or production cost), for lines with a known cost, so `sales - cost = profit`. Hidden from people who cannot see profit.

## 0.3.0
- Ledger "by cashier": bills, cancelled, discounts, payment split, sold and profit per cashier; CSV too.

## 0.3.0
- `group=counter` (same columns as cashier, blank counter shown as "No counter") and `group=payment` (cash/UPI/card/udhaar: bills, sold, share). CSV for both.

## 0.4.0
- `GET stock/` (items on hand, low flag, value at purchase price; prices only with catalog.edit), `GET purchases/` (by day, supplier or item; paid and still owed), `GET expenses/` (expenses per day: monthly amounts cut into day-shares that add up exactly to the month, plus electricity per unit sold). Each has a `.csv`. Plan lock: `reports`; the expenses one also needs `expenses`.

## 0.5.0
- Ledger shows credit notes (`returns` block, `net_total_paise`) and takes their profit off.

## 0.6.0
- Day-end sheet: `GET day-end/` and `day-end.csv` join one day's sales by payment type, returns, expenses/profit (owner only) and every cash-drawer shift with its short or extra.

## 0.7.0
- Reorder list: low items by supplier with suggested quantity, CSV.
