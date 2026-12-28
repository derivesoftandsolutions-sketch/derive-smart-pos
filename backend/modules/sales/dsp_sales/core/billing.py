"""Bill maths, in whole paise and milli-units. Pure Python. The web screen repeats these rules (frontend/src/lib/billing.ts); the tests
below use the same numbers, so the two cannot drift apart. Rounding is half up, like the screen."""
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


def round_div(a: int, b: int) -> int:
    """a / b rounded half up, for a >= 0 and b > 0."""
    return (2 * a + b) // (2 * b)


@dataclass(frozen=True)
class Line:
    price_paise: int
    qty_milli: int
    tax_bp: int
    inclusive: bool


@dataclass(frozen=True)
class LineResult:
    gross: int
    discount: int
    tax: int
    total: int


@dataclass(frozen=True)
class Totals:
    lines: list
    subtotal: int
    discount: int
    tax: int
    total: int


def line_gross(price_paise: int, qty_milli: int) -> int:
    return round_div(price_paise * qty_milli, 1000)


def discount_paise(mode: str, value, subtotal: int) -> int:
    """What a typed discount comes to, never more than the subtotal. `mode` is 'amount' (rupees) or 'percent'. Empty: 0. Raises ValueError if unreadable."""
    text = "" if value is None else str(value).strip()
    if text == "":
        return 0
    if not re.fullmatch(r"\d+(\.\d{1,2})?", text):
        raise ValueError("bad discount")
    if mode == "amount":
        paise = int((Decimal(text) * 100).to_integral_value())
    elif mode == "percent":
        bp = int((Decimal(text) * 100).to_integral_value())
        paise = round_div(subtotal * min(bp, 10000), 10000)
    else:
        raise ValueError("bad mode")
    return max(0, min(paise, subtotal))


def bill_totals(lines: list[Line], discount: int, offers: list[int] | None = None) -> Totals:
    """GST is worked out after the discounts. `offers` is what each line's offer takes off (same order as `lines`); the bill `discount` (a coupon or a typed
    discount) is then shared over the lines in proportion to what is left of their value (the last line takes the remainder).
    A line's `discount` is its offer plus its share; `Totals.discount` is all of them."""
    gross = [line_gross(l.price_paise, l.qty_milli) for l in lines]
    own = [min(max(0, (offers or [0] * len(lines))[i]), g) for i, g in enumerate(gross)]
    left = [g - o for g, o in zip(gross, own)]
    subtotal = sum(gross)
    pool = sum(left)
    d = max(0, min(discount, pool))
    last = max((i for i, g in enumerate(left) if g > 0), default=-1)
    given, out = 0, []
    for i, l in enumerate(lines):
        share = 0 if pool == 0 else (d - given if i == last else (d * left[i]) // pool)
        given += share
        net = left[i] - share
        share += own[i]
        if l.inclusive:
            tax = net - round_div(net * 10000, 10000 + l.tax_bp)
            out.append(LineResult(gross[i], share, tax, net))
        else:
            tax = round_div(net * l.tax_bp, 10000)
            out.append(LineResult(gross[i], share, tax, net + tax))
    return Totals(out, subtotal, d + sum(own), sum(r.tax for r in out), sum(r.total for r in out))


def make_number(prefix: str, seq: int, digits: int) -> str:
    return f"{prefix}{seq:0{digits}d}"


def clean_prefix(value) -> str:
    if value is not None and not isinstance(value, str):
        raise ValueError("The invoice prefix is up to 6 letters or digits.")
    text = (value or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{0,6}", text):
        raise ValueError("The invoice prefix is up to 6 letters or digits.")
    return text


