"""Offer and coupon rules. Pure Python, whole paise, milli-units. An offer takes money off a bill line; a coupon takes money off the whole bill.

Several offers can match one line: the one that gives the customer the most wins (they never add up). A coupon works on the bill after the offers.
"""
import re
from datetime import date

KINDS = ("percent", "amount", "bxgy")           # % off | rupees off each unit | buy X get Y free
SCOPES = ("all", "category", "product")
COUPON_KINDS = ("percent", "amount")
MAX_PAISE = 1_000_000_000
MAX_IDS = 200


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def round_div(a: int, b: int) -> int:
    return (2 * a + b) // (2 * b)


def clean_name(value, what: str = "The offer name") -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if len(text) < 2 or len(text) > 60:
        raise RuleError("BAD_NAME", f"{what} must be 2 to 60 letters.")
    return text


def clean_code(value) -> str:
    text = (value or "").strip().upper() if isinstance(value, str) else ""
    if not re.fullmatch(r"[A-Z0-9]{3,20}", text):
        raise RuleError("BAD_CODE", "A coupon code is 3 to 20 letters or digits, like DIWALI10.")
    return text


def clean_bp(value, what: str) -> int:
    """A percent typed as 10 or 12.5 (string or number) -> basis points 1000 / 1250. From 0.01 to 100."""
    text = str(value).strip() if value is not None and not isinstance(value, bool) else ""
    if not re.fullmatch(r"\d+(\.\d{1,2})?", text):
        raise RuleError("BAD_PERCENT", f"{what}: type a percent like 10 or 12.5.")
    bp = round(float(text) * 100)
    if bp < 1 or bp > 10000:
        raise RuleError("BAD_PERCENT", f"{what}: a percent from 0.01 to 100.")
    return bp


def clean_paise(value, what: str, *, allow_zero: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > MAX_PAISE or (value == 0 and not allow_zero):
        raise RuleError("BAD_AMOUNT", f"{what}: type an amount in rupees.")
    return value


def clean_count(value, what: str, high: int = 1000) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > high:
        raise RuleError("BAD_COUNT", f"{what}: a whole number from 1 to {high}.")
    return value


def clean_date(value, what: str):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise RuleError("BAD_DATE", f"{what}: write the date like 2026-11-24.") from None


def clean_ids(value) -> list[str]:
    if not isinstance(value, list) or not value or len(value) > MAX_IDS or not all(isinstance(v, str) and 0 < len(v) <= 40 for v in value):
        raise RuleError("BAD_SCOPE", "Choose at least one category or product.")
    return list(dict.fromkeys(value))


def running(starts: date | None, ends: date | None, today: date) -> bool:
    return (starts is None or starts <= today) and (ends is None or today <= ends)


def status_of(active: bool, starts: date | None, ends: date | None, today: date) -> str:
    if not active:
        return "off"
    if starts and today < starts:
        return "scheduled"
    if ends and today > ends:
        return "expired"
    return "running"


def matches(offer: dict, line: dict) -> bool:
    if offer["scope"] == "all":
        return True
    if offer["scope"] == "category":
        return line.get("category_id") in offer["scope_ids"]
    return line["product_id"] in offer["scope_ids"]


def line_discount(offer: dict, line: dict) -> int:
    """What this offer takes off one bill line (never more than the line's value)."""
    gross, price, qty = line["gross_paise"], line["price_paise"], line["qty_milli"]
    if offer["kind"] == "percent":
        d = round_div(gross * offer["percent_bp"], 10000)
    elif offer["kind"] == "amount":
        d = round_div(min(offer["amount_paise"], price) * qty, 1000)
    else:  # buy X get Y free: every full group of X+Y units has Y free
        group = (offer["buy_qty"] + offer["free_qty"]) * 1000
        d = round_div(price * (qty // group) * offer["free_qty"] * 1000, 1000)
    return max(0, min(d, gross))


def evaluate_lines(offers: list[dict], lines: list[dict]) -> list[tuple[int, dict | None]]:
    """For each line: (discount, the offer that gave it). `offers` are the running ones."""
    out = []
    for line in lines:
        best, best_offer = 0, None
        for o in offers:
            if matches(o, line):
                d = line_discount(o, line)
                if d > best:
                    best, best_offer = d, o
        out.append((best, best_offer))
    return out


def coupon_amount(coupon: dict, subtotal: int) -> int:
    """What the coupon takes off a bill worth `subtotal` (after the offers)."""
    if coupon["kind"] == "percent":
        d = round_div(subtotal * coupon["percent_bp"], 10000)
        if coupon["max_discount_paise"]:
            d = min(d, coupon["max_discount_paise"])
    else:
        d = coupon["amount_paise"]
    return max(0, min(d, subtotal))


# ---- gifts: a free item handed over when enough of the chosen products (or categories) are on the bill ----
GIFT_SCOPES = ("product", "category")
GIFT_TRIGGERS = ("qty", "spend")      # qty: buy enough units of chosen items; spend: the whole bill reaches an amount


def clean_stock(value):
    """Gifts left in the shop: empty = not counted."""
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 1_000_000:
        raise RuleError("BAD_COUNT", "Gifts in stock: a whole number from 0, or leave it empty.")
    return value


def gift_qty(gift: dict, lines: list[dict], bill_paise: int = 0) -> int:
    """How many of this gift the bill earns, never more than the stock.
    qty trigger: one for every `buy_qty` units of the chosen products. spend trigger: one when the bill (after offers) reaches `min_bill_paise`."""
    if gift.get("trigger") == "spend":
        n = 1 if gift.get("min_bill_paise", 0) > 0 and bill_paise >= gift["min_bill_paise"] else 0
    else:
        bought = sum(l["qty_milli"] for l in lines if matches(gift, l))
        n = bought // (gift["buy_qty"] * 1000)
    if gift.get("stock") is not None:
        n = min(n, gift["stock"])
    return max(0, n)
