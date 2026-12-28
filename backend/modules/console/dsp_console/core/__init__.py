"""Subscription rules for the developer console. Pure Python: no Django, no network.

A shop is `new` (no plan yet), `active`, `expiring` (active, 14 days or less left), `grace` (ended, still inside the grace days),
`expired`, or `suspended` (stopped by the developer, whatever the dates say).
"""
import base64
import json
from datetime import date, timedelta

# What a plan can switch on. Keys are the ones the POS asks about; the shop's own modules use the same words.
FEATURES: dict[str, str] = {
    "customers": "Customers and udhaar",
    "purchases": "Purchases and suppliers",
    "expenses": "Expenses",
    "reports": "Ledger and reports",
    "offers": "Offers and coupons",
    "counters": "Several billing counters",
    "messaging": "WhatsApp and Telegram messages",
    "loyalty": "Loyalty points",
    "scales": "Weighing scale",
    "gst": "GST reports and sending to the CA",
    "giftcards": "Gift cards",
    "meetings": "Online meetings",
    "oilmill": "Oil mill POS",
}
EXPIRING_DAYS = 14
DEFAULT_GRACE = 7
STATES = ("new", "active", "expiring", "grace", "expired", "suspended")


def clean_features(keys) -> list[str]:
    """Only known feature keys, each once, in the standard order."""
    wanted = {str(k) for k in (keys or [])}
    return [k for k in FEATURES if k in wanted]


def shop_state(ends_on: date | None, today: date, grace_days: int, suspended: bool) -> str:
    if suspended:
        return "suspended"
    if ends_on is None:
        return "new"
    if ends_on >= today:
        return "expiring" if (ends_on - today).days <= EXPIRING_DAYS else "active"
    return "grace" if (today - ends_on).days <= grace_days else "expired"


def add_months(d: date, months: int) -> date:
    """The same day `months` later; the end of a shorter month if needed (31 Jan + 1 month = 28/29 Feb)."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return date(year, month, 28)


def period_end(start: date, months: int) -> date:
    """The last day of a period that starts on `start` and lasts `months` months."""
    return add_months(start, months) - timedelta(days=1)


def canonical(payload: dict) -> bytes:
    """The exact bytes that are signed: sorted keys, no spaces. Both sides must make the same bytes."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


KEY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_key(rand) -> str:
    """An activation key like DSP-7KQ2-M9XA-3BTD; `rand` picks one of a list (secrets.choice)."""
    raw = "".join(rand(KEY_ALPHABET) for _ in range(12))
    return "DSP-" + "-".join(raw[i:i + 4] for i in range(0, 12, 4))


def clean_key(text: str) -> str:
    t = "".join(ch for ch in str(text or "").upper() if ch.isalnum())
    if t.startswith("DSP"):
        t = t[3:]
    return "DSP-" + "-".join(t[i:i + 4] for i in range(0, 12, 4)) if len(t) == 12 and all(c in KEY_ALPHABET for c in t) else ""
