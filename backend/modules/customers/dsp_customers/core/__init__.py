"""Rules for customers and their udhaar (credit) account. Money is whole paise. Positive balance = the customer owes the shop."""
import re

MAX_PAISE = 1_000_000_000      # 1 crore rupees, for a payment, a limit or a correction
METHODS = ("cash", "upi", "card")
KINDS = ("sale", "sale_cancel", "sale_return", "payment", "adjust")


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_name(value) -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if len(text) < 2 or len(text) > 80:
        raise RuleError("BAD_NAME", "Write the customer's name (2 to 80 letters).")
    return text


def clean_phone(value) -> str:
    """Optional. Digits only after removing spaces, dashes and a leading +91 or 0; a mobile number is 10 digits."""
    if value in (None, ""):
        return ""
    digits = re.sub(r"[\s\-()]", "", str(value))
    digits = re.sub(r"^(\+91|91|0)(?=\d{10}$)", "", digits)
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise RuleError("BAD_PHONE", "A mobile number has 10 digits and starts with 6, 7, 8 or 9.")
    return digits


def clean_email(value) -> str:
    """Optional. Lower case; one @ and a dot in the part after it."""
    if value in (None, ""):
        return ""
    text = str(value).strip().lower()
    if len(text) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        raise RuleError("BAD_EMAIL", "Write the email like name@example.com, or leave it empty.")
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
        raise RuleError("BAD_METHOD", "Choose how the customer paid: cash, UPI or card.")
    return value


# ---- GST: a customer's GSTIN and state decide the tax split and which GSTR-1 table the bill goes to ----
STATE_CODES = frozenset("01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 26 27 29 30 31 32 33 34 35 36 37 38 97".split())
_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_GSTIN = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]")


def gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        product = _ALPHABET.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _ALPHABET[(36 - total % 36) % 36]


def clean_gstin(value) -> str:
    """A GSTIN: 15 characters, a real state code, and the right check character. Empty is fine (not registered)."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RuleError("BAD_GSTIN", "The GSTIN must be text.")
    text = value.strip().upper().replace(" ", "")
    if not text:
        return ""
    if not _GSTIN.fullmatch(text) or text[:2] not in STATE_CODES or gstin_check_char(text[:14]) != text[14]:
        raise RuleError("BAD_GSTIN", "That GSTIN is not valid. Check the 15 characters.")
    return text


def clean_state(value) -> str:
    if value is None or value == "":
        return ""
    if not isinstance(value, str) or value.strip() not in STATE_CODES:
        raise RuleError("BAD_STATE", "Choose a state from the list.")
    return value.strip()
