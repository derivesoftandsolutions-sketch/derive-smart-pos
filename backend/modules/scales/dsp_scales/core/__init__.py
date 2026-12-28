"""Scale rules. Pure Python, no Django. Validates the shop's scale settings; reading the scale itself happens in the cashier's browser."""

MODES = ("basket", "single", "both")
CONNECTIONS = ("serial", "helper", "simulator")   # serial = scale on this computer's COM port (RS-232 or USB); helper = a small program on the scale's PC sends the weight (tablets, phones); simulator = on-screen test scale
KEEP_LINES = 30                                  # the helper's latest lines kept for the billing screens to pick up
MAX_BATCH = 50
PROFILES = ("auto", "status_comma", "weight_only", "custom")
UNITS = ("auto", "kg", "g", "lb")
PARITIES = ("none", "even", "odd")
FLOWS = ("none", "hardware")
BAUDS = (1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200)
MAX_PINS = 12


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_choice(value, allowed: tuple, label: str):
    if value not in allowed:
        raise RuleError("BAD_VALUE", f"{label}: choose one of {', '.join(str(a) for a in allowed)}.")
    return value


def clean_int(value, label: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuleError("BAD_VALUE", f"{label}: a whole number.")
    if not low <= value <= high:
        raise RuleError("BAD_VALUE", f"{label}: from {low} to {high}.")
    return value


def clean_text(value, label: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise RuleError("BAD_VALUE", f"{label}: text.")
    value = value.strip()
    if len(value) > max_len:
        raise RuleError("BAD_VALUE", f"{label}: at most {max_len} characters.")
    return value


def clean_pins(value) -> list[str]:
    """The loose items pinned on the billing screen: product ids, no repeats, at most MAX_PINS."""
    import uuid
    if not isinstance(value, list):
        raise RuleError("BAD_VALUE", "Pinned items: a list of products.")
    out: list[str] = []
    for v in value:
        try:
            s = str(uuid.UUID(str(v)))
        except ValueError:
            raise RuleError("BAD_VALUE", "Pinned items: a product is not valid.") from None
        if s not in out:
            out.append(s)
    if len(out) > MAX_PINS:
        raise RuleError("BAD_VALUE", f"Pin at most {MAX_PINS} items.")
    return out


def clean_pattern(value) -> str:
    """A custom line pattern for the browser (JavaScript syntax). It needs a `weight` group: (?<weight>...)."""
    text = clean_text(value, "Line pattern", 160)
    if text and "(?<weight>" not in text:
        raise RuleError("BAD_VALUE", "Line pattern: it must contain a group named weight, like (?<weight>[0-9.]+).")
    return text


def clean_lines(value) -> list[str]:
    """Lines a helper program read from the scale: text only, short, at most MAX_BATCH."""
    if not isinstance(value, list):
        raise RuleError("BAD_VALUE", "lines: a list of text lines.")
    out = []
    for v in value[:MAX_BATCH]:
        if isinstance(v, str) and v.strip():
            out.append(v.replace("\x00", "")[:120])
    return out
