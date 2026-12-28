"""Masters rules. Pure Python, no Django. A rate is kept in basis points (hundredths of a percent): 5% = 500, 2.5% = 250."""
import re
from decimal import Decimal, InvalidOperation

MAX_NAME = 80

# What a new shop starts with. All of it can be changed or hidden on the screens.
DEFAULT_UNITS = [  # code, name, decimals allowed in a quantity
    ("pcs", "Pieces", 0), ("box", "Box", 0), ("pack", "Pack", 0), ("dozen", "Dozen", 0),
    ("kg", "Kilogram", 3), ("g", "Gram", 0), ("l", "Litre", 3), ("ml", "Millilitre", 0), ("m", "Metre", 2),
]
DEFAULT_TAX_RATES = (0, 5, 12, 18, 28)  # GST slabs, percent
DEFAULT_CURRENCY = {"code": "INR", "symbol": "₹", "name": "Indian Rupee", "decimals": 2}


class RuleError(ValueError):
    """A rule was broken. `.code` is machine-readable, str(self) is for the person."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def clean_name(value, what: str = "Name") -> str:
    if not isinstance(value, str):
        raise RuleError("BAD_NAME", f"{what} is needed.")
    text = " ".join(value.split())
    if not text:
        raise RuleError("BAD_NAME", f"{what} is needed.")
    if len(text) > MAX_NAME:
        raise RuleError("BAD_NAME", f"{what} is too long (most {MAX_NAME} characters).")
    return text


def name_key(value: str) -> str:
    return value.casefold()


def clean_unit_code(value) -> str:
    text = value.strip().lower() if isinstance(value, str) else ""
    if not re.fullmatch(r"[a-z]{1,8}", text):
        raise RuleError("BAD_CODE", "A unit code is 1 to 8 letters, like kg or pcs.")
    return text


def clean_decimals(value, high: int = 3) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)) or not str(value).strip().isdigit() or int(value) > high:
        raise RuleError("BAD_DECIMALS", f"Decimals is a whole number from 0 to {high}.")
    return int(value)


def parse_rate(value) -> int:
    """'5' or 2.5-as-text or 18 -> basis points. At most two decimals, 0 to 100 percent. Floats are refused."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise RuleError("BAD_RATE", "Type the tax rate as a number, like 5 or 2.5.")
    text = str(value).strip()
    if not re.fullmatch(r"\d+(\.\d+)?", text):  # plain digits only: no signs, no 1e2, no nan
        raise RuleError("BAD_RATE", "Type the tax rate as a number, like 5 or 2.5.")
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise RuleError("BAD_RATE", "Type the tax rate as a number, like 5 or 2.5.") from None
    if not d.is_finite() or d < 0 or d > 100:
        raise RuleError("BAD_RATE", "A tax rate is between 0 and 100 percent.")
    bp = d * 100
    if bp != bp.to_integral_value():
        raise RuleError("BAD_RATE", "A tax rate has at most two decimals.")
    return int(bp)


def format_rate(bp: int) -> str:
    """500 -> '5', 250 -> '2.5', 1850 -> '18.5'."""
    whole, frac = divmod(int(bp), 100)
    return f"{whole}" + (f".{frac:02d}".rstrip("0") if frac else "")


def clean_hsn(value) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if text and not re.fullmatch(r"\d{4}|\d{6}|\d{8}", text):
        raise RuleError("BAD_HSN", "An HSN code has 4, 6 or 8 digits.")
    return text


def clean_currency_code(value) -> str:
    text = value.strip().upper() if isinstance(value, str) else ""
    if not re.fullmatch(r"[A-Z]{3}", text):
        raise RuleError("BAD_CODE", "A currency code is 3 letters, like INR.")
    return text


def clean_symbol(value) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > 4 or re.search(r"\s", text):
        raise RuleError("BAD_SYMBOL", "A currency symbol is 1 to 4 characters, like ₹.")
    return text
