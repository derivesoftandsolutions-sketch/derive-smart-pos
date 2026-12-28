"""Shift and cash-drawer rules in whole paise. Pure Python.

A shift is one person's turn at the till: they start with a float, the drawer takes and gives cash, and at the end they count it.
The system works out what the drawer SHOULD hold; the difference to the count is the shortage or the extra."""

MIN_NOTE = 3
MAX_NOTE = 200
MAX_PAISE = 10**10          # 10 crore rupees: a typing mistake, not a drawer


def expected_cash(*, opening: int, cash_sales: int, cash_payments: int, moves_in: int, cash_cancelled: int, cash_refunded: int, moves_out: int) -> int:
    """The cash that should be in the drawer: the float, plus cash taken, minus cash given back."""
    return opening + cash_sales + cash_payments + moves_in - cash_cancelled - cash_refunded - moves_out


def difference(counted: int, expected: int) -> int:
    """+ more cash than expected (extra), - less (short), 0 exact."""
    return counted - expected


def verdict(diff: int) -> str:
    return "exact" if diff == 0 else ("extra" if diff > 0 else "short")


def clean_paise(value, what: str, *, allow_zero: bool = True) -> int:
    """Money typed as whole paise (the page sends paise). Refuses text, decimals, negatives and silly sizes."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{what}: enter an amount.")
    if value < 0 or (value == 0 and not allow_zero) or value > MAX_PAISE:
        raise ValueError(f"{what}: enter an amount between {'0' if allow_zero else '0.01'} and {MAX_PAISE // 100:,} rupees.")
    return value


def clean_note(value, what: str = "The note", *, required: bool = True) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text and not required:
        return ""
    if not MIN_NOTE <= len(text) <= MAX_NOTE:
        raise ValueError(f"{what}: write {MIN_NOTE} to {MAX_NOTE} characters.")
    return text
