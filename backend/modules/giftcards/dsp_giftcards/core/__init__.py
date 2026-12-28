"""Gift card rules. Pure Python, no Django. Money in paise."""
import re
import secrets

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"        # no 0/O or 1/I: a code read out over the phone or typed from a card
MIN_PAISE = 100
MAX_PAISE = 10_000_000                                # Rs.1,00,000 on one card
METHODS = ("cash", "upi", "card")
KINDS = ("issue", "use", "restore", "give_back", "adjust", "void")


class RuleError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def new_code() -> str:
    return "GC" + "".join(secrets.choice(ALPHABET) for _ in range(8))


def clean_code(value) -> str:
    """What a person typed or scanned, as the stored code: capitals, no spaces or dashes."""
    text = re.sub(r"[\s-]", "", value).upper() if isinstance(value, str) else ""
    if not re.fullmatch(r"[A-Z0-9]{4,24}", text):
        raise RuleError("BAD_CODE", "Type the gift card code (letters and digits).")
    return text


def show_code(code: str) -> str:
    """GC7K2M9QXA -> GC7K-2M9Q-XA, easier to read out."""
    return "-".join(code[i:i + 4] for i in range(0, len(code), 4))


def clean_amount(value, what: str = "The amount", *, signed: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuleError("BAD_AMOUNT", f"{what}: an amount in paise.")
    if signed:
        if value == 0 or abs(value) > MAX_PAISE:
            raise RuleError("BAD_AMOUNT", f"{what}: not zero and at most Rs.1,00,000.")
    elif not MIN_PAISE <= value <= MAX_PAISE:
        raise RuleError("BAD_AMOUNT", f"{what}: from Rs.1 to Rs.1,00,000.")
    return value


def add_months(day, months: int):
    """The same day `months` later (the 31st becomes the last day of a shorter month)."""
    import calendar
    y, m = divmod(day.month - 1 + months, 12)
    y, m = day.year + y, m + 1
    return day.replace(year=y, month=m, day=min(day.day, calendar.monthrange(y, m)[1]))
