"""Pure rules for the ledger: which dates, how rows turn into CSV lines."""
from datetime import date, timedelta

MAX_DAYS = 366
GROUPS = ("day", "product", "cashier", "counter", "payment")
PAY_NAMES = {"cash": "Cash", "upi": "UPI", "card": "Card", "credit": "Udhaar", "wallet": "Store credit", "giftcard": "Gift card"}


def rupees(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    p = abs(paise)
    return f"{sign}{p // 100}.{p % 100:02d}"


def qty_text(milli: int) -> str:
    whole, frac = divmod(milli, 1000)
    return f"{whole}" if not frac else f"{whole}.{frac:03d}".rstrip("0")


def parse_period(day_from: str, day_to: str, today: date) -> tuple[date, date]:
    """Dates as YYYY-MM-DD. Missing or wrong: the last 30 days up to today. At most one year; 'from' after 'to' is swapped."""
    def one(text: str):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    end = one(day_to) or today
    start = one(day_from) or end - timedelta(days=29)
    if start > end:
        start, end = end, start
    if (end - start).days >= MAX_DAYS:
        start = end - timedelta(days=MAX_DAYS - 1)
    return start, end


def csv_lines(rows: list[dict], group: str, with_profit: bool) -> list[list[str]]:
    if group == "product":
        head = ["Item", "Code", "Quantity", "Sold"] + (["Profit (before GST)", "Lines without purchase price"] if with_profit else [])
        body = [[r["name"], r["code"], qty_text(r["qty_milli"]), rupees(r["total_paise"])] + ([rupees(r["profit_paise"]), str(r["unknown_lines"])] if with_profit else []) for r in rows]
    elif group == "payment":
        head = ["Payment", "Bills", "Sold", "Share of sales (%)"]
        body = [[r["name"], str(r["bills"]), rupees(r["total_paise"]), f'{r["share_bp"] // 100}.{r["share_bp"] % 100:02d}'] for r in rows]
    elif group in ("cashier", "counter"):
        head = ["Cashier" if group == "cashier" else "Counter", "Bills", "Cancelled", "Discount", "GST", "Cash", "UPI", "Card", "Udhaar", "Store credit", "Gift card", "Sold"] + (["Profit (before GST)", "Lines without purchase price"] if with_profit else [])
        body = [[r["name"], str(r["bills"]), str(r["cancelled"]), rupees(r["discount_paise"]), rupees(r["tax_paise"]), rupees(r["cash_paise"]), rupees(r["upi_paise"]), rupees(r["card_paise"]),
                 rupees(r["credit_paise"]), rupees(r["wallet_paise"]), rupees(r["giftcard_paise"]), rupees(r["total_paise"])] + ([rupees(r["profit_paise"]), str(r["unknown_lines"])] if with_profit else []) for r in rows]
    else:
        head = ["Date", "Bills", "Cancelled", "Discount", "GST", "Sold"] + (["Profit (before GST)", "Lines without purchase price"] if with_profit else [])
        body = [[r["date"], str(r["bills"]), str(r["cancelled"]), rupees(r["discount_paise"]), rupees(r["tax_paise"]), rupees(r["total_paise"])]
                + ([rupees(r["profit_paise"]), str(r["unknown_lines"])] if with_profit else []) for r in rows]
    return [head] + body


# ---- stock, purchase and daily-expense reports: columns for the CSV (header, row key, kind) ----
REPORTS = {
    "stock": [("Item", "name", "t"), ("Code", "code", "t"), ("Category", "category", "t"), ("Unit", "unit", "t"), ("In stock", "stock_milli", "q"),
              ("Reorder level", "reorder_milli", "q"), ("Low", "low", "b"), ("Purchase price", "cost_paise", "m"), ("Stock value", "value_paise", "m")],
    "purchases:day": [("Date", "date", "t"), ("Purchases", "count", "i"), ("Total", "total_paise", "m"), ("Paid", "paid_paise", "m"), ("Still owed", "due_paise", "m")],
    "purchases:supplier": [("Supplier", "name", "t"), ("Purchases", "count", "i"), ("Total", "total_paise", "m"), ("Paid", "paid_paise", "m"), ("Still owed", "due_paise", "m")],
    "purchases:item": [("Item", "name", "t"), ("Quantity", "qty_milli", "q"), ("Total", "total_paise", "m"), ("Average price per unit", "avg_cost_paise", "m")],
    "expenses": [("Date", "date", "t"), ("Fixed (spread over the month)", "fixed_paise", "m"), ("Electricity per unit", "unit_paise", "m"), ("Total expenses", "total_paise", "m"),
                 ("Sold", "sales_paise", "m")],
}
PURCHASE_GROUPS = ("day", "supplier", "item")


def table_lines(columns: list[tuple], rows: list[dict], hide: tuple = ()) -> list[list[str]]:
    """Rows as CSV lines. `hide`: row keys left out (purchase prices for a person who may not see them)."""
    cols = [c for c in columns if c[1] not in hide]

    def cell(value, kind: str) -> str:
        if value is None:
            return ""
        return {"m": lambda v: rupees(v), "q": lambda v: qty_text(v), "i": str, "b": lambda v: "yes" if v else "", "t": str}[kind](value)
    return [[c[0] for c in cols]] + [[cell(r.get(c[1]), c[2]) for c in cols] for r in rows]
