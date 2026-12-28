"""Counters: make a link, pair a device once, say who is signed in on it, keep the plan's limit."""
import ipaddress
from datetime import timedelta
import socket

from django.db import transaction
from django.utils import timezone

from dsp_sales.django_app.models import Invoice

from ..core import (LINK_HOURS, RuleError, clean_base_url, clean_host_name, clean_name, device_label, digest, lowest_free_number, new_secret, pairing_end, status_of)
from . import conf, mdns
from .models import Counter, Setting


class CountersError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *args):
    try:
        return fn(*args)
    except RuleError as exc:
        raise CountersError(exc.code, exc.message) from None


# ---------------------------------------------------------------- settings
DEFAULTS = {"require_link": "0", "base_url": "", "use_name": "0", "host_name": "derivepos"}


def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.values_list("key", "value"))}
    return {"require_link": m["require_link"] == "1", "base_url": m["base_url"], "use_name": m["use_name"] == "1", "host_name": m["host_name"],
            "name_service": mdns.status(), "limit": conf.max_counters(), "used": Counter.objects.filter(is_active=True).count()}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    for key, value in data.items():
        if key == "require_link":
            if not isinstance(value, bool):
                raise CountersError("BAD_SETTING", "That option is on or off.")
            Setting.objects.update_or_create(key=key, defaults={"value": "1" if value else "0"})
        elif key == "use_name":
            if not isinstance(value, bool):
                raise CountersError("BAD_SETTING", "That option is on or off.")
            Setting.objects.update_or_create(key=key, defaults={"value": "1" if value else "0"})
        elif key == "host_name":
            Setting.objects.update_or_create(key=key, defaults={"value": _wrap(clean_host_name, value)})
        elif key == "base_url":
            Setting.objects.update_or_create(key=key, defaults={"value": _wrap(clean_base_url, value)})
        else:
            raise CountersError("BAD_SETTING", "That setting does not exist.")
    s = get_settings()
    conf.audit("counters.settings_changed", actor=actor, target_type="counters", target_id="counters", detail={k: s[k] for k in ("require_link", "base_url", "use_name", "host_name")}, ip=ip)
    return s


def network_addresses() -> list[str]:
    """This computer's addresses on the shop network (like 192.168.1.20): what a phone must type to reach it."""
    found: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))          # sends nothing; only asks which network card would be used
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    out: list[str] = []
    for a in found:
        try:
            ip = ipaddress.ip_address(a)
        except ValueError:
            continue
        if ip.is_private and not ip.is_loopback and not ip.is_link_local and a not in out:
            out.append(a)
    return out


# ---------------------------------------------------------------- counters
def _active_count(exclude: Counter | None = None) -> int:
    qs = Counter.objects.filter(is_active=True)
    return qs.exclude(pk=exclude.pk).count() if exclude else qs.count()


def _check_limit(exclude: Counter | None = None) -> None:
    limit = conf.max_counters()
    if _active_count(exclude) >= limit:
        raise CountersError("PLAN_LIMIT", f"Your plan allows {limit} counter(s) at a time. Switch one off or remove it first, or upgrade the plan.", 402)


def _link(c: Counter, base: str = "") -> str:
    """A fresh link secret for `c`. Until a device uses it the owner can show it again; once used, only its hash stays. The old link and the old device stop working."""
    raw = new_secret()
    c.link_hash, c.link_expires_at, c.link_base, c.link_token = digest(raw), timezone.now() + timedelta(hours=LINK_HOURS), base, raw
    c.device_hash = c.device_label = c.cashier_id = c.cashier_name = ""
    c.paired_at = c.paired_until = c.last_seen_at = None
    return raw


def _name_taken(name: str, exclude: Counter | None = None) -> bool:
    qs = Counter.objects.filter(name__iexact=name)
    return (qs.exclude(pk=exclude.pk) if exclude else qs).exists()


@transaction.atomic
def create_counter(actor, data: dict, ip: str = "") -> tuple[Counter, str]:
    _check_limit()
    number = lowest_free_number(set(Counter.objects.values_list("number", flat=True)))
    name = _wrap(clean_name, data.get("name") or f"Counter {number}")
    if _name_taken(name):
        raise CountersError("NAME_TAKEN", "There is already a counter with that name.", 409)
    c = Counter(number=number, name=name, daily=bool(data.get("daily", False)))
    raw = _link(c, _wrap(clean_base_url, data.get("base", "")))
    c.save()
    conf.audit("counter.created", actor=actor, target_type="counter", target_id=c.id, detail={"name": c.name, "daily": c.daily}, ip=ip)
    return c, raw


def get_counter(pk) -> Counter | None:
    try:
        return Counter.objects.filter(pk=pk).first()
    except (ValueError, TypeError):
        return None


@transaction.atomic
def update_counter(actor, c: Counter, data: dict, ip: str = "") -> Counter:
    if "name" in data:
        name = _wrap(clean_name, data["name"])
        if _name_taken(name, c):
            raise CountersError("NAME_TAKEN", "There is already a counter with that name.", 409)
        c.name = name
    if "daily" in data:
        if not isinstance(data["daily"], bool):
            raise CountersError("BAD_VALUE", "Daily use is on or off.")
        c.daily = data["daily"]
        if c.device_hash:        # applies to the device that is already paired, too
            c.paired_until = pairing_end(c.daily, timezone.localtime())
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise CountersError("BAD_VALUE", "Switch on or off: true or false.")
        if data["is_active"] and not c.is_active:
            _check_limit(c)
        c.is_active = data["is_active"]
    c.save()
    conf.audit("counter.updated", actor=actor, target_type="counter", target_id=c.id, detail={"name": c.name, "daily": c.daily, "active": c.is_active}, ip=ip)
    return c


def new_link(actor, c: Counter, base: str = "", ip: str = "") -> str:
    raw = _link(c, _wrap(clean_base_url, base))
    c.save()
    conf.audit("counter.link_made", actor=actor, target_type="counter", target_id=c.id, detail={"name": c.name}, ip=ip)
    return raw


def open_link(c: Counter) -> str:
    """The link secret of a link nobody has used yet (and that has not run out), so its QR can be shown again. Else empty."""
    if c.link_token and c.link_hash and not c.device_hash and (not c.link_expires_at or c.link_expires_at > timezone.now()):
        return c.link_token
    return ""


def unpair(actor, c: Counter, ip: str = "") -> Counter:
    """Disconnect the device. Its link stops working too; make a new link to connect another device."""
    c.link_hash, c.link_expires_at, c.link_token = "", None, ""
    c.device_hash = c.device_label = c.cashier_id = c.cashier_name = ""
    c.paired_at = c.paired_until = c.last_seen_at = None
    c.save()
    conf.audit("counter.unpaired", actor=actor, target_type="counter", target_id=c.id, detail={"name": c.name}, ip=ip)
    return c


def delete_counter(actor, c: Counter, ip: str = "") -> None:
    name, cid = c.name, c.id
    c.delete()
    conf.audit("counter.deleted", actor=actor, target_type="counter", target_id=cid, detail={"name": name}, ip=ip)


# ---------------------------------------------------------------- the device side (no sign-in yet)
def claim(token: str, device_secret: str, user_agent: str = "", ip: str = "") -> tuple[Counter, str]:
    """The device opens its link. First time: it is paired and gets a secret to keep. The same device opening it again is fine; another device is refused."""
    c = Counter.objects.filter(link_hash=digest(token)).first() if isinstance(token, str) and 20 <= len(token) <= 100 else None
    if c is None:
        conf.audit("counter.claim_refused", detail={"why": "unknown link"}, ip=ip)
        raise CountersError("LINK_INVALID", "This link does not work. Ask the owner for a new one.", 404)
    if not c.is_active:
        raise CountersError("COUNTER_OFF", "This counter is switched off.", 403)
    now = timezone.now()
    if c.device_hash:
        if device_secret and digest(device_secret) == c.device_hash:
            return c, device_secret
        conf.audit("counter.claim_refused", target_type="counter", target_id=c.id, detail={"why": "already used"}, ip=ip)
        raise CountersError("LINK_USED", "This link was already used on another device. Ask the owner for a new link.", 409)
    if c.link_expires_at and c.link_expires_at < now:
        raise CountersError("LINK_EXPIRED", "This link has expired. Ask the owner for a new one.", 410)
    raw = new_secret()
    c.device_hash, c.device_label, c.link_token = digest(raw), device_label(user_agent), ""
    c.paired_at, c.paired_until, c.last_seen_at = now, pairing_end(c.daily, timezone.localtime(now)), now   # just connected: alive, waiting for a cashier
    c.save()
    conf.audit("counter.paired", target_type="counter", target_id=c.id, detail={"name": c.name, "device": c.device_label}, ip=ip)
    return c, raw


def device_counter(device_secret: str) -> tuple[Counter | None, str]:
    """(counter, "") for a paired device, else (None, reason): none | expired | off."""
    if not device_secret:
        return None, "none"
    c = Counter.objects.filter(device_hash=digest(device_secret)).first()
    if c is None:
        return None, "none"
    if not c.is_active:
        return None, "off"
    if c.paired_until and c.paired_until < timezone.now():
        return None, "expired"
    return c, ""


def login_gate(device_secret: str, user) -> str | None:
    """Called by the sign-in page's backend for every sign-in. With "cashiers sign in only on connected counters" switched on, a cashier
    on an unpaired device is refused. The owner and managers can sign in anywhere. Returns the message to show, or None to let them in."""
    if getattr(user, "role", "") != "cashier" or not get_settings()["require_link"]:
        return None
    c, why = device_counter(device_secret)
    if c is not None:
        return None
    return {"expired": "This device's counter link has ended for today. Ask the owner for a new link.",
            "off": "This counter is switched off."}.get(why, "This device is not connected to a billing counter. Ask the owner for a counter link.")


def device_seen(device_secret: str) -> None:
    """A paired device that has not been signed in yet (its connect or sign-in page) is still alive: the counter shows as connected, waiting for a cashier."""
    c, _ = device_counter(device_secret)
    if c is not None and (c.last_seen_at is None or (timezone.now() - c.last_seen_at).total_seconds() > 10):
        c.last_seen_at = timezone.now()
        c.save(update_fields=["last_seen_at"])


def heartbeat(user, device_secret: str) -> Counter | None:
    """The billing screen calls in every few seconds: this device is alive and this person is signed in on it."""
    c, _ = device_counter(device_secret)
    if c is None:
        return None
    c.last_seen_at, c.cashier_id, c.cashier_name = timezone.now(), str(user.id), user.display_name
    c.save(update_fields=["last_seen_at", "cashier_id", "cashier_name"])
    return c


def sign_off(user, device_secret: str) -> None:
    """The cashier signs out: the counter no longer shows them."""
    c, _ = device_counter(device_secret)
    if c is not None and c.cashier_id == str(user.id):
        c.cashier_id = c.cashier_name = ""
        c.save(update_fields=["cashier_id", "cashier_name"])


# ---------------------------------------------------------------- what the owner sees
def counter_dict(c: Counter, now=None, with_stats: bool = True) -> dict:
    now = now or timezone.now()
    expired = bool(c.paired_until and c.paired_until < now)
    last_bill, bills, total = None, 0, 0
    if with_stats and c.cashier_id and c.device_hash:
        today = timezone.localdate(now)
        mine = Invoice.objects.filter(cashier_id=c.cashier_id, status="active", created_at__date=today)
        bills, total = mine.count(), sum(mine.values_list("total_paise", flat=True))
        last_bill = mine.order_by("-created_at").values_list("created_at", flat=True).first()
    status = status_of(paired=bool(c.device_hash), expired=expired, last_seen=c.last_seen_at, last_bill=last_bill, now=now) if c.is_active else "off"
    return {"id": str(c.id), "number": c.number, "name": c.name, "daily": c.daily, "is_active": c.is_active, "status": status,
            "device": c.device_label, "paired_at": c.paired_at, "paired_until": c.paired_until, "last_seen_at": c.last_seen_at,
            "cashier": c.cashier_name if status in ("online", "billing") else "", "signed_in": bool(c.cashier_id), "last_cashier": c.cashier_name,
            "bills_today": bills, "sold_today_paise": total, "last_bill_at": last_bill,
            "link_base": c.link_base, "link_open": bool(c.link_hash and not c.device_hash and (not c.link_expires_at or c.link_expires_at > now))}


def list_counters() -> list[dict]:
    now = timezone.now()
    return [counter_dict(c, now) for c in Counter.objects.all()]
