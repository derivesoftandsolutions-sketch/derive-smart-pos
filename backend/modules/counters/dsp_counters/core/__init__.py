"""Pure rules for billing counters: tokens, names, link and pairing times, online status. No Django, no database."""
import hashlib
import re
import secrets
from datetime import datetime, timedelta

LINK_HOURS = 24            # a new link must be opened on the device within this time
ONLINE_SECONDS = 45        # a counter that has not called in for this long shows as offline (the page calls in every 15 seconds)
BILLING_MINUTES = 3        # a bill saved this recently = "billing now"
BASE_URL = re.compile(r"^https?://[A-Za-z0-9.-]{1,100}(:\d{1,5})?$")


class RuleError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def digest(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def clean_name(value) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 40:
        raise RuleError("BAD_NAME", "Give the counter a name of up to 40 letters, like Counter 1.")
    return " ".join(value.split())


def clean_base_url(value) -> str:
    """The address phones should open, like http://192.168.1.20:3010. Empty = work it out from the page."""
    if value in (None, ""):
        return ""
    if not isinstance(value, str) or not BASE_URL.match(value.strip().rstrip("/")):
        raise RuleError("BAD_URL", "Type the address like http://192.168.1.20:3010")
    return value.strip().rstrip("/")


HOST_NAME = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,28})[a-z0-9]$")


def clean_host_name(value) -> str:
    """The name phones use instead of a number: letters, digits and dashes, 3 to 30 long (it becomes derivepos.local)."""
    v = value.strip().lower() if isinstance(value, str) else ""
    if not HOST_NAME.match(v):
        raise RuleError("BAD_NAME", "The name is 3 to 30 letters, digits or dashes, like derivepos.")
    return v


def lowest_free_number(used: set[int]) -> int:
    n = 1
    while n in used:
        n += 1
    return n


def pairing_end(daily: bool, now: datetime) -> datetime | None:
    """A daily-use device stays paired until the owner removes it; otherwise it works until midnight (the shop's own time)."""
    if daily:
        return None
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


def status_of(*, paired: bool, expired: bool, last_seen: datetime | None, last_bill: datetime | None, now: datetime) -> str:
    """not_connected | expired | offline | online | billing"""
    if not paired:
        return "not_connected"
    if expired:
        return "expired"
    if last_seen is None or (now - last_seen).total_seconds() > ONLINE_SECONDS:
        return "offline"
    if last_bill is not None and (now - last_bill).total_seconds() <= BILLING_MINUTES * 60:
        return "billing"
    return "online"


def device_label(user_agent: str) -> str:
    """A short name for the phone or computer from its browser text, so the owner can tell devices apart."""
    ua = user_agent or ""
    kind = next((n for k, n in (("iPad", "iPad"), ("iPhone", "iPhone"), ("Android", "Android"), ("Windows", "Windows PC"), ("Macintosh", "Mac"), ("Linux", "Linux PC")) if k in ua), "Device")
    if "Tablet" in ua and kind == "Android":
        kind = "Android tablet"
    elif kind == "Android" and "Mobile" not in ua:
        kind = "Android tablet"
    browser = next((n for k, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Chrome/", "Chrome"), ("Firefox/", "Firefox"), ("Safari/", "Safari")) if k in ua), "")
    return f"{kind} · {browser}" if browser else kind
