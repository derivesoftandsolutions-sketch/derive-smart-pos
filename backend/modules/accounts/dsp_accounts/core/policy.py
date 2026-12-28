"""Rules for names, passwords and PINs. Pure Python. Each check returns an error message or None."""
import re

EMAIL_RE = re.compile(r"^[a-z0-9][a-z0-9._%+-]*@[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
COMMON_PASSWORDS = {
    "password", "password1", "12345678", "123456789", "1234567890", "qwerty123", "qwertyuiop", "iloveyou",
    "admin123", "admin1234", "welcome1", "letmein123", "11111111", "00000000", "abcd1234", "password123",
}
WEAK_PINS = {"1234", "4321", "0123", "1111", "2222", "3333", "4444", "5555", "6666", "7777", "8888", "9999",
             "0000", "12345", "123456", "654321", "1234567", "12345678", "000000", "111111", "123123"}


def normalize_email(raw: str) -> str:
    return (raw or "").strip().lower()


def check_email(email: str) -> str | None:
    if len(email or "") > 254 or not EMAIL_RE.match(email or ""):
        return "Enter a valid email address, for example name@shop.com."
    return None


def check_password(password: str, email: str = "", min_length: int = 8) -> str | None:
    if not isinstance(password, str) or len(password) < min_length:
        return f"Password must be at least {min_length} characters."
    if len(password) > 128:
        return "Password is too long (128 characters at most)."
    if password.lower() in COMMON_PASSWORDS or (email and password.lower() == email.lower()):
        return "That password is too easy to guess. Choose another."
    if len(set(password)) < 3:
        return "That password is too easy to guess. Choose another."
    return None


def check_pin(pin: str, min_length: int = 4, max_length: int = 8) -> str | None:
    if not isinstance(pin, str) or not pin.isdigit() or not (min_length <= len(pin) <= max_length):
        return f"PIN must be {min_length} to {max_length} digits."
    if pin in WEAK_PINS or len(set(pin)) == 1:
        return "That PIN is too easy to guess. Choose another."
    return None


CASHIER_DIGITS = 4
MAX_CASHIER_NO = 10 ** CASHIER_DIGITS - 1
_SKIP_WORDS = {"and", "the", "of", "&"}
TEMP_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no look-alikes (0/O, 1/l/I)


def first_name_of(name: str) -> str:
    """The first word of a person's name, letters and digits only, lower case: "Sam Kumar" -> "sam"."""
    word = ((name or "").strip().split() or [""])[0]
    return "".join(ch for ch in word.lower() if ch.isascii() and ch.isalnum())[:20]


def domain_from_company(name: str) -> str:
    """"ROOT & SEED PRODUCTS" -> "rs.com": the first letters of the first two real words."""
    words = [w for w in (name or "").replace("&", " & ").split() if w.lower() not in _SKIP_WORDS]
    letters = "".join(w[0].lower() for w in words[:2] if w[0].isascii() and w[0].isalnum())
    return (letters or "shop") + ".com"


def clean_domain(raw: str) -> str:
    """Accept "rs", "RS", "rs.com", "@rs.com"; return "rs.com". Empty when nothing usable."""
    text = "".join(ch for ch in (raw or "").lower().lstrip("@") if ch.isascii() and (ch.isalnum() or ch in "-."))
    text = text.strip(".-")
    if not text:
        return ""
    return text if "." in text else text + ".com"


def login_id(first_name: str, number: int, domain: str) -> str:
    """sam + 1 + rs.com -> sam0001@rs.com. A name with no usable letters becomes "cashier"."""
    return f"{first_name_of(first_name) or 'cashier'}{number:0{CASHIER_DIGITS}d}@{domain}"
