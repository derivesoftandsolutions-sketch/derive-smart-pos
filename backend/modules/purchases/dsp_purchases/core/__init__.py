"""Rules for purchases (stock bought from suppliers) and the supplier account. Money is whole paise. Positive balance = the shop owes the supplier."""
import re

MAX_PAISE = 1_000_000_000
MAX_LINES = 100
METHODS = ("cash", "upi", "card", "bank")


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_name(value) -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if len(text) < 2 or len(text) > 80:
        raise RuleError("BAD_NAME", "Write the supplier's name (2 to 80 letters).")
    return text


def clean_phone(value) -> str:
    if value in (None, ""):
        return ""
    digits = re.sub(r"[\s\-()]", "", str(value))
    digits = re.sub(r"^(\+91|91|0)(?=\d{10}$)", "", digits)
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise RuleError("BAD_PHONE", "A mobile number has 10 digits and starts with 6, 7, 8 or 9.")
    return digits


def clean_gstin(value) -> str:
    if value in (None, ""):
        return ""
    text = str(value).strip().upper()
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", text):
        raise RuleError("BAD_GSTIN", "A GSTIN has 15 letters and digits, like 33ABCDE1234F1Z5.")
    return text


def clean_text(value, limit: int, what: str) -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if len(text) > limit:
        raise RuleError("TOO_LONG", f"{what} can be at most {limit} letters.")
    return text


def clean_paise(value, what: str, *, allow_zero: bool = True, signed: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuleError("BAD_AMOUNT", f"{what}: type an amount.")
    low = -MAX_PAISE if signed else 0
    if value < low or value > MAX_PAISE or (value == 0 and not allow_zero):
        raise RuleError("BAD_AMOUNT", f"{what}: type an amount from {'1 paise' if not allow_zero else '0'} up to 1,00,00,000 rupees.")
    return value


def clean_method(value) -> str:
    if value not in METHODS:
        raise RuleError("BAD_METHOD", "Choose how you paid: cash, UPI, card or bank.")
    return value


def line_tax(base_paise: int, tax_bp: int, inclusive: bool) -> tuple[int, int]:
    """(GST on the line, what the line costs with GST) from the cost as typed. Inclusive: the typed cost already holds the GST. Exclusive: GST is added on top."""
    if tax_bp <= 0:
        return 0, base_paise
    if inclusive:
        return base_paise - (2 * base_paise * 10000 + (10000 + tax_bp)) // (2 * (10000 + tax_bp)), base_paise
    tax = (2 * base_paise * tax_bp + 10000) // 20000
    return tax, base_paise + tax


def cost_before_gst(cost_paise: int, tax_bp: int, inclusive: bool) -> int:
    """The unit cost without the GST that can be claimed back: what profit should be worked out from."""
    if tax_bp <= 0 or not inclusive:
        return cost_paise
    return (2 * cost_paise * 10000 + (10000 + tax_bp)) // (2 * (10000 + tax_bp))


def line_total(qty_milli: int, cost_paise: int) -> int:
    """Cost of a line: cost per unit x quantity, rounded half-up to the paisa."""
    return (qty_milli * cost_paise + 500) // 1000
