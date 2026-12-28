"""The yearly-rhythm of sending bills to the CA: which period is due, when, and how a bill looks as a text document. Pure Python."""
import datetime as dt

REMIND_DAYS = 2
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def last_period(today: dt.date, filing: str) -> dict:
    """The latest finished month (or quarter): {from, to, key, label}."""
    if filing == "quarterly":
        q, y = (today.month - 1) // 3 - 1, today.year
        if q < 0:
            q, y = 3, y - 1
        start = dt.date(y, q * 3 + 1, 1)
        end = dt.date(y, q * 3 + 3, 1)
        end = (end.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        return {"from": start, "to": end, "key": f"{y}-q{q + 1}", "label": f"{MONTHS[q * 3][:3]} to {MONTHS[q * 3 + 2][:3]} {y}"}
    y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    start = dt.date(y, m, 1)
    end = (start.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
    return {"from": start, "to": end, "key": f"{y}-{m:02d}", "label": f"{MONTHS[m - 1]} {y}"}


def due_date(period_end: dt.date, day: int) -> dt.date:
    """The chosen day (1 to 28) of the month after the period ends."""
    first = period_end + dt.timedelta(days=1)
    return dt.date(first.year, first.month, max(1, min(28, day)))


def state_of(today: dt.date, due: dt.date, sent: bool) -> str:
    """sent | wait (more than 2 days away) | soon (2 days or less) | due (today) | overdue."""
    if sent:
        return "sent"
    if today > due:
        return "overdue"
    if today == due:
        return "due"
    return "soon" if (due - today).days <= REMIND_DAYS else "wait"


def _money(p: int) -> str:
    sign = "-" if p < 0 else ""
    p = abs(p)
    return f"{sign}{p // 100:,}.{p % 100:02d}"


def _qty(m: int) -> str:
    return f"{m // 1000}" if m % 1000 == 0 else f"{m / 1000:.3f}".rstrip("0")


def document_lines(d: dict, width: int = 92) -> list[str]:
    """One bill or credit note as plain text lines."""
    bar = "-" * width
    shop, cust = d.get("shop", {}), d.get("customer", {})
    out = [(shop.get("name") or "Shop").center(width)]
    for part in (shop.get("address", ""), shop.get("place", "")):
        if part:
            out += [ln.center(width) for ln in part.splitlines() if ln.strip()]
    sub = " | ".join(x for x in (shop.get("phone") and f"Ph {shop['phone']}", shop.get("gstin") and f"GSTIN {shop['gstin']}") if x)
    if sub:
        out.append(sub.center(width))
    out.append(bar)
    note = d["kind"] == "note"
    out.append(("CREDIT NOTE " if note else "TAX INVOICE ") + d["number"] + ("   *** CANCELLED ***" if d.get("status") == "cancelled" else ""))
    out.append(f"Date: {d['date']} {d.get('time', '')}".rstrip())
    if note:
        out.append(f"Against bill: {d.get('invoice_number', '')}   Reason: {d.get('reason', '')}")
    if cust.get("name") or cust.get("gstin"):
        out.append("Buyer: " + " | ".join(x for x in (cust.get("name"), cust.get("phone"), cust.get("gstin") and f"GSTIN {cust['gstin']}") if x))
    if d.get("pos"):
        out.append(f"Place of supply: {d['pos']}")
    out += [bar, f"{'Item':<30}{'HSN':<9}{'Qty':>9} {'Rate':>10}{'GST':>6}{'Amount':>13}", bar]
    for ln in d["lines"]:
        out.append(f"{ln['name'][:29]:<30}{(ln.get('hsn') or '-')[:8]:<9}{_qty(ln['qty_milli']) + ' ' + ln.get('unit', ''):>9} {_money(ln['price_paise']):>10}{ln['rate_bp'] / 100:>5g}%{_money(ln['total_paise']):>13}")
    out.append(bar)
    for label, key in (("Subtotal", "subtotal_paise"), ("Discount", "discount_paise")):
        if d.get(key) or key == "subtotal_paise":
            out.append(f"{label:>{width - 14}}{_money(d.get(key, 0)):>14}")
    out.append(f"{'GST included':>{width - 14}}{_money(d['tax_paise']):>14}")
    out.append(f"{'TOTAL':>{width - 14}}{_money(d['total_paise']):>14}")
    if d.get("pay"):
        out.append(f"Paid by: {d['pay']}")
    return out
