"""Catalog rules. Pure Python, no Django. Money is whole paise, quantities are whole thousandths (milli-units); never floats."""
import re
from decimal import Decimal, InvalidOperation

# unit -> how many decimal places a quantity may have (pieces are whole; weights and volumes may be fractional).
# Only a fallback for plain Python use; the running app reads the units from the masters module.
DEFAULT_UNITS = {"pcs": 0, "box": 0, "pack": 0, "dozen": 0, "kg": 3, "g": 0, "l": 3, "ml": 0, "m": 2}
MAX_PRICE_PAISE = 10_000_000_000       # 10 crore rupees: anything above is a typing slip
MAX_QTY_MILLI = 1_000_000_000          # a million units
MAX_NAME = 120
REASONS = ("opening", "purchase", "production", "return", "damage", "correction")
SYSTEM_REASONS = ("sale", "sale_cancel")  # written only by the sales module, never picked by hand


class RuleError(ValueError):
    """A rule was broken. `.code` is machine-readable, str(self) is for the person."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def clean_name(value, what: str = "Name") -> str:
    text = " ".join(str(value or "").split())
    if not text:
        raise RuleError("BAD_NAME", f"{what} is needed.")
    if len(text) > MAX_NAME:
        raise RuleError("BAD_NAME", f"{what} is too long (most {MAX_NAME} characters).")
    return text


def name_key(value: str) -> str:
    return value.casefold()


def clean_code(value, what: str) -> str | None:
    """SKU or barcode: optional, no spaces, up to 40 characters. Empty means none."""
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) > 40 or re.search(r"\s", text):
        raise RuleError("BAD_CODE", f"{what} has no spaces and is at most 40 characters.")
    return text


def parse_rupees(value) -> int:
    """'49.50' or 49 -> 4950 paise. Refuses floats, negatives, more than two decimals."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise RuleError("BAD_PRICE", "Type the price as a number, like 49.50.")
    try:
        d = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        raise RuleError("BAD_PRICE", "Type the price as a number, like 49.50.") from None
    if not d.is_finite() or d < 0:
        raise RuleError("BAD_PRICE", "The price cannot be negative.")
    paise = d * 100
    if paise != paise.to_integral_value():
        raise RuleError("BAD_PRICE", "A price has at most two decimals (paise).")
    paise = int(paise)
    if paise > MAX_PRICE_PAISE:
        raise RuleError("BAD_PRICE", "That price is too large. Check the digits.")
    return paise


def parse_optional_rupees(value) -> int | None:
    """Like parse_rupees, but an empty value means 'not given' (None)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return parse_rupees(value)


def parse_qty(value, unit: str, units: dict | None = None, *, signed: bool = False) -> int:
    """'2.5' -> 2500 milli. The unit decides how many decimals are allowed."""
    units = units or DEFAULT_UNITS
    if unit not in units:
        raise RuleError("BAD_UNIT", "Choose a unit from the list.")
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise RuleError("BAD_QTY", "Type the quantity as a number, like 2.5.")
    try:
        d = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        raise RuleError("BAD_QTY", "Type the quantity as a number, like 2.5.") from None
    if not d.is_finite() or (d < 0 and not signed):
        raise RuleError("BAD_QTY", "The quantity cannot be negative.")
    places = units[unit]
    scaled = d * (10 ** places)
    if scaled != scaled.to_integral_value():
        raise RuleError("BAD_QTY", "Whole numbers only for pcs." if places == 0 else f"At most {places} decimals for {unit}.")
    milli = int(d * 1000)
    if abs(milli) > MAX_QTY_MILLI:
        raise RuleError("BAD_QTY", "That quantity is too large. Check the digits.")
    return milli


def format_qty(milli: int) -> str:
    """2500 -> '2.5', 12000 -> '12', -500 -> '-0.5'."""
    sign = "-" if milli < 0 else ""
    whole, frac = divmod(abs(int(milli)), 1000)
    return f"{sign}{whole}" + (f".{frac:03d}".rstrip("0") if frac else "")


def clean_hsn(value) -> str:
    text = str(value or "").strip()
    if text and not re.fullmatch(r"\d{4}|\d{6}|\d{8}", text):
        raise RuleError("BAD_HSN", "An HSN code has 4, 6 or 8 digits.")
    return text


def is_low(track_stock: bool, stock_milli: int, reorder_milli: int | None, default_milli: int) -> bool:
    level = default_milli if reorder_milli is None else reorder_milli
    return bool(track_stock) and stock_milli <= level


def clean_prefix(value) -> str:
    """The letters that start every code the shop generates: 0 to 6 letters or digits, kept upper case."""
    if value is not None and not isinstance(value, str):
        raise RuleError("BAD_PREFIX", "The code prefix is up to 6 letters or digits.")
    text = (value or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{0,6}", text):
        raise RuleError("BAD_PREFIX", "The code prefix is up to 6 letters or digits.")
    return text


def make_code(prefix: str, number: int, width: int = 8) -> str:
    """('P', 1) -> 'P00000001'. The same code is printed as a QR or a barcode and typed by a scanner."""
    return f"{prefix}{int(number):0{width}d}"
