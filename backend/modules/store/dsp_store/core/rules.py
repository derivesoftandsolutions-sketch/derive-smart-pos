"""Shop-detail rules. Pure Python, no Django."""
import re

GST_STATES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana",
    "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland",
    "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand",
    "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh", "97": "Other Territory",
}
_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_GSTIN = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]")


class RuleError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        product = _ALPHABET.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _ALPHABET[(36 - total % 36) % 36]


def clean_text(value, label: str, limit: int, *, multiline: bool = False) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RuleError("BAD_TEXT", f"{label} must be text.")
    text = value.replace("\r\n", "\n").strip()
    if not multiline:
        text = " ".join(text.split())
    if len(text) > limit:
        raise RuleError("TOO_LONG", f"{label} can have at most {limit} characters.")
    return text


def clean_gstin(value) -> str:
    text = clean_text(value, "The GSTIN", 15).upper().replace(" ", "")
    if not text:
        return ""
    if not _GSTIN.fullmatch(text) or text[:2] not in GST_STATES or gstin_check_char(text[:14]) != text[14]:
        raise RuleError("BAD_GSTIN", "That GSTIN is not valid. Check the 15 characters.")
    return text


def clean_pincode(value) -> str:
    text = clean_text(value, "The pincode", 6)
    if text and not re.fullmatch(r"[1-9]\d{5}", text):
        raise RuleError("BAD_PINCODE", "A pincode has 6 digits.")
    return text


def clean_phone(value) -> str:
    text = clean_text(value, "The phone number", 20)
    digits = re.sub(r"[\s-]", "", text)
    if text and not re.fullmatch(r"\+?\d{8,15}", digits):
        raise RuleError("BAD_PHONE", "Type a phone number with 8 to 15 digits.")
    return digits


def clean_email(value) -> str:
    text = clean_text(value, "The email", 120).lower()
    if text and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        raise RuleError("BAD_EMAIL", "That email address does not look right.")
    return text


def clean_upi(value) -> str:
    text = clean_text(value, "The UPI id", 60).lower()
    if text and not re.fullmatch(r"[a-z0-9._-]{2,}@[a-z][a-z0-9]{1,}", text):
        raise RuleError("BAD_UPI", "A UPI id looks like shopname@bank.")
    return text


def clean_state(value) -> str:
    text = clean_text(value, "The state", 2)
    if text and text not in GST_STATES:
        raise RuleError("BAD_STATE", "Choose a state from the list.")
    return text


def clean_code_prefix(value) -> str:
    """The shop's code letters, like RS: up to 6 letters or digits, upper case. Product codes and bill numbers both start with it."""
    text = clean_text(value, "The shop code", 6).upper()
    if text and not re.fullmatch(r"[A-Z0-9]{1,6}", text):
        raise RuleError("BAD_CODE_PREFIX", "The shop code is up to 6 letters or digits, like RS.")
    return text
