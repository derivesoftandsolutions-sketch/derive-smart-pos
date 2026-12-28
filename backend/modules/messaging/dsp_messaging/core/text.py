"""The words that go out. Pure Python."""
from __future__ import annotations


def rupees(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    p = abs(int(paise))
    return f"{sign}₹{p // 100:,}.{p % 100:02d}"


def mask_number(raw: str) -> str:
    """For the log: never the whole number."""
    d = "".join(c for c in str(raw) if c.isdigit())
    return f"…{d[-4:]}" if len(d) >= 4 else "…"


def invoice_text(inv: dict) -> str:
    """A bill as a short message. `inv` is the sales module's invoice dict."""
    shop = (inv.get("shop") or {}).get("name") or "Your shop"
    lines = [f"{shop}", f"Bill {inv.get('number', '')}"]
    for l in inv.get("lines") or []:
        lines.append(f"{l.get('name', '')} x {l.get('qty', '')} = {rupees(l.get('total_paise', 0))}")
    if inv.get("discount_paise"):
        lines.append(f"Discount -{rupees(inv['discount_paise'])}")
    lines.append(f"Total {rupees(inv.get('total_paise', 0))}")
    if inv.get("credit_paise"):
        lines.append(f"Due (udhaar) {rupees(inv['credit_paise'])}")
    lines.append("Thank you!")
    return "\n".join(lines)


def reminder_text(name: str, shop: str, due_paise: int) -> str:
    """A polite note about what a customer owes (udhaar)."""
    who = (name or "").split(" ")[0] or "there"
    return f"Hello {who}, a gentle reminder from {shop or 'your shop'}: {rupees(due_paise)} is due on your account. Please pay when you can. Thank you!"


def clean_text(text: str, limit: int = 1000) -> str:
    """Offer text from the shop: no control characters, no blank-line floods, at most `limit` characters."""
    rows = [" ".join(row.split()) for row in str(text or "").replace("\x00", "").splitlines()]
    return "\n".join(r for r in rows if r)[:limit]
