"""Rules for the monthly expense sheet. Money is whole paise. Nothing here touches the database."""
import re
import uuid
from datetime import date

FIXED = ("rent", "electricity", "labor", "transport", "water")
FIXED_LABELS = {"rent": "Shop rent", "electricity": "Electricity", "labor": "Labor charges", "transport": "Transport charges", "water": "Water charges"}
MAX_PAISE = 1_000_000_000          # 1 crore rupees
MAX_ROWS = 20
MAX_NAME = 40
MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_month(text) -> str:
    if not isinstance(text, str) or not MONTH.match(text):
        raise RuleError("BAD_MONTH", "Choose a month.")
    return text


def month_of(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _paise(value, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > MAX_PAISE:
        raise RuleError("BAD_AMOUNT", f"{label}: type an amount from 0 up to 1,00,00,000 rupees.")
    return value


def _name(value, what: str) -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if not text or len(text) > MAX_NAME:
        raise RuleError("BAD_NAME", f"Write a name for the {what} (up to {MAX_NAME} letters).")
    return text


def empty_sheet() -> dict:
    return {**{k: 0 for k in FIXED}, "custom": [], "unit_rates": [], "targets": []}


def clean_sheet(data) -> dict:
    """Check what the screen sent and return the sheet in its stored shape. Unknown keys are refused, not ignored."""
    if not isinstance(data, dict):
        raise RuleError("BAD_SHEET", "Nothing to save.")
    extra = set(data) - set(FIXED) - {"custom", "unit_rates", "targets"}
    if extra:
        raise RuleError("BAD_SHEET", "That expense does not exist.")
    out = empty_sheet()
    for key in FIXED:
        if key in data:
            out[key] = _paise(data[key], FIXED_LABELS[key])
    custom = data.get("custom", [])
    units = data.get("unit_rates", [])
    if not isinstance(custom, list) or not isinstance(units, list) or len(custom) > MAX_ROWS or len(units) > MAX_ROWS:
        raise RuleError("BAD_SHEET", f"Up to {MAX_ROWS} rows in each list.")
    seen = {v.lower() for v in FIXED_LABELS.values()}
    for row in custom:
        if not isinstance(row, dict):
            raise RuleError("BAD_SHEET", "Each extra expense needs a name and an amount.")
        name = _name(row.get("name"), "extra expense")
        if name.lower() in seen:
            raise RuleError("DUPLICATE", f"“{name}” is already in the list.")
        seen.add(name.lower())
        out["custom"].append({"name": name, "amount_paise": _paise(row.get("amount_paise"), name)})
    out["targets"] = _clean_targets(data.get("targets", []), out["custom"])
    used = set()
    for row in units:
        if not isinstance(row, dict):
            raise RuleError("BAD_SHEET", "Each unit needs a category and a charge.")
        try:
            cid = str(uuid.UUID(str(row.get("category_id"))))
        except ValueError:
            raise RuleError("BAD_UNIT", "Choose the category for each unit.") from None
        if cid in used:
            raise RuleError("DUPLICATE", "A category can be listed only once.")
        used.add(cid)
        name = _name(row.get("name"), "unit")
        out["unit_rates"].append({"category_id": cid, "name": name, "rate_paise": _paise(row.get("rate_paise"), name)})
    return out


def _clean_targets(raw, custom: list[dict]) -> list[dict]:
    """Targets are what the day's profit should cover, shown on the dashboard as achieved or how much is still to achieve.
    A target is linked to an expense (`rent`, `labor`, ... or `custom:<name in lower case>`) and follows its amount, or it is the shop's own
    (`own`, with a name and a monthly amount, like a shop loan). The order of the list is the order the profit pays them in."""
    if not isinstance(raw, list) or len(raw) > MAX_ROWS:
        raise RuleError("BAD_SHEET", f"Up to {MAX_ROWS} targets.")
    custom_names = {c["name"].lower(): c["name"] for c in custom}
    out, seen = [], set()
    for row in raw:
        if not isinstance(row, dict):
            raise RuleError("BAD_SHEET", "Each target needs a name and an amount.")
        source = row.get("source")
        if source in FIXED:
            key, name, amount = source, FIXED_LABELS[source], 0
        elif isinstance(source, str) and source.startswith("custom:"):
            if source[7:] not in custom_names:
                raise RuleError("BAD_TARGET", "A target points to an expense that is not in the list.")
            key, name, amount = source, custom_names[source[7:]], 0
        elif source == "own":
            name = _name(row.get("name"), "target")
            key, amount = "own:" + name.lower(), _paise(row.get("amount_paise"), name)
            if amount == 0:
                raise RuleError("BAD_AMOUNT", f"{name}: type the monthly amount.")
        else:
            raise RuleError("BAD_TARGET", "Choose what the target is for.")
        if key in seen:
            raise RuleError("DUPLICATE", f"“{name}” is already a target.")
        seen.add(key)
        out.append({"source": source, "name": name, "amount_paise": amount})
    return out


def resolve_targets(sheet: dict) -> list[dict]:
    """The targets with their monthly amount worked out from the sheet. A target whose amount is 0 is left out."""
    custom = {c["name"].lower(): c["amount_paise"] for c in sheet.get("custom", [])}
    out = []
    for t in sheet.get("targets", []):
        src = t["source"]
        amount = sheet.get(src, 0) if src in FIXED else custom.get(src[7:], 0) if src.startswith("custom:") else t["amount_paise"]
        if amount:
            out.append({"key": t["source"] if src != "own" else "own:" + t["name"].lower(), "name": t["name"], "monthly_paise": amount})
    return out
