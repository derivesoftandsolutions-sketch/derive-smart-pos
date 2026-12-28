"""Pure oil mill rules: no Django. Money in paise, quantities in milli-units (1 kg = 1000)."""


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_text(value, what: str, *, maxlen: int = 120, required: bool = False) -> str:
    v = (value or "").strip() if isinstance(value, str) or value is None else None
    if v is None:
        raise RuleError("BAD_TEXT", f"{what} must be text.")
    if required and not v:
        raise RuleError("BAD_TEXT", f"{what} is needed.")
    if len(v) > maxlen:
        raise RuleError("BAD_TEXT", f"{what} is at most {maxlen} characters.")
    return v


def positive_milli(value, what: str, *, allow_zero: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuleError("BAD_QTY", f"{what} must be a whole number of milli-units.")
    if value < 0 or (value == 0 and not allow_zero):
        raise RuleError("BAD_QTY", f"{what} must be more than zero.")
    return value


def paise(value, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise RuleError("BAD_AMOUNT", f"{what} must be an amount in paise, zero or more.")
    return value


def batch_number(prefix: str, day, serial: int) -> str:
    """GN-281226-001: two letters of the oil/seed, the day, a running number for that day."""
    p = "".join(ch for ch in (prefix or "").upper() if ch.isalnum())[:2].ljust(2, "X")
    return f"{p}-{day:%d%m%y}-{serial:03d}"


def figures(seed_milli: int, seed_cost_paise: int, oil_milli: int, cake_milli: int, cake_rate_paise: int) -> dict:
    """What one pressing gave. Cake is valued at its rate (paise per kg of cake); the rest of the seed cost falls on the oil.

    yield_bp          oil as a share of seed, in basis points (10000 = 100%)
    seed_per_unit_milli  seed used for one unit (1 litre or 1 kg) of oil, in milli-units
    oil_cost_paise    cost of the whole oil output
    oil_unit_paise    cost of one unit of oil
    """
    cake_value = cake_milli * cake_rate_paise // 1000
    oil_cost = max(0, seed_cost_paise - cake_value)
    return {
        "yield_bp": (oil_milli * 10000) // seed_milli if seed_milli else 0,
        "cake_value_paise": cake_value,
        "oil_cost_paise": oil_cost,
        "oil_unit_paise": (oil_cost * 1000) // oil_milli if oil_milli else 0,
        "seed_per_unit_milli": (seed_milli * 1000) // oil_milli if oil_milli else 0,
        "wastage_milli": max(0, seed_milli - oil_milli - cake_milli) if cake_milli else 0,
    }
