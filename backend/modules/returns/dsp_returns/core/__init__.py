"""Sales-return rules in whole paise and milli-units. Pure Python.

A return takes some of the items of one bill back. Its money is worked out from what the bill itself charged for those items
(price, the discount they got and the GST on them), never from today's prices."""

REFUND_METHODS = ("cash", "upi", "card", "credit")      # how money goes back to a customer; credit = onto the customer's store credit (no cash leaves the till)
MAX_REASON = 200
MIN_REASON = 3


def round_div(a: int, b: int) -> int:
    """a / b rounded half up, for a >= 0 and b > 0."""
    return (2 * a + b) // (2 * b)


def share(amount: int, returned_before: int, returned_now: int, sold: int) -> int:
    """The part of `amount` (a line's gross, discount, GST or total) that belongs to `returned_now` more units, when `returned_before` came back earlier.
    Worked out from the running total, so the returns of one line always add up to exactly the line's amount, never a paisa more or less."""
    if sold <= 0:
        return 0
    return round_div(amount * (returned_before + returned_now), sold) - round_div(amount * returned_before, sold)


def split_refund(total: int, dues_room: int) -> tuple[int, int]:
    """(taken off what the customer owes, handed back as money). The udhaar part of the bill is cancelled first, only the rest is paid out."""
    off_dues = max(0, min(total, dues_room))
    return off_dues, total - off_dues


def prepaid_back(total: int, wallet: int, gift: int, returned_before: int, returned_now: int, wallet_before: int, gift_before: int) -> tuple[int, int]:
    """(back to store credit, back to the gift card) for a return worth `returned_now`, when `returned_before` of the bill came back earlier.
    The part of the bill paid in advance goes back in the same proportion as the goods, from the running total, so all the returns of one bill add up to exactly what was paid that way."""
    prepaid = wallet + gift
    if total <= 0 or prepaid <= 0:
        return 0, 0
    now = round_div(prepaid * min(total, returned_before + returned_now), total) - round_div(prepaid * min(total, returned_before), total)
    w = min(round_div(now * wallet, prepaid), wallet - wallet_before)
    g = min(now - w, gift - gift_before)
    w = min(now - g, wallet - wallet_before)
    return max(0, w), max(0, g)


def make_number(seq: int, digits: int = 5) -> str:
    return f"CN{seq:0{digits}d}"


def clean_reason(value) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not MIN_REASON <= len(text) <= MAX_REASON:
        raise ValueError(f"Write why it is returned ({MIN_REASON} to {MAX_REASON} characters).")
    return text
