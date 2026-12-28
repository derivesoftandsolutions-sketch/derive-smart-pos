"""Reads the host's MESSAGING_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

from dsp_messaging.core import urllib_transport

log = logging.getLogger("dsp_messaging")


def get(name: str, default=None):
    return getattr(settings, f"MESSAGING_{name}", default)


def secret_key() -> str:
    return settings.SECRET_KEY


def _call(name: str, default, *args):
    path = get(name, "")
    if not path:
        return default
    try:
        return import_string(path)(*args)
    except Exception:
        log.exception("messaging provider %s failed", name)
        return default


def transport():
    """The function that talks to Meta and Telegram. Tests replace it with MESSAGING_TRANSPORT."""
    path = get("TRANSPORT", "")
    return import_string(path) if path else urllib_transport


def default_country() -> str:
    return str(get("DEFAULT_COUNTRY", "91"))


def feature_allowed(key: str = "messaging") -> bool:
    return bool(_call("FEATURE_CHECK", True, key)) if get("FEATURE_CHECK", "") else True


def shop() -> dict:
    """{"name": ...} of this shop, for the help request."""
    return _call("SHOP", {}) or {}


def invoice(invoice_id) -> dict | None:
    """The sales module's invoice dict (with lines), or None."""
    return _call("INVOICE", None, invoice_id)


def customers(q: str) -> list[dict]:
    """[{"name", "phone"}] of the shop's customers who have a phone number."""
    return _call("CUSTOMERS", [], q) or []


def dues() -> list[dict]:
    """[{"name", "phone", "due_paise"}]: customers who owe the shop money and have a phone number."""
    return _call("DUES", []) or []


def support() -> dict:
    """How the shop reaches us: {"email", "phone", "whatsapp"}; empty values are hidden on the screen."""
    s = get("SUPPORT", {}) or {}
    return {k: str(s.get(k, "") or "") for k in ("email", "phone", "whatsapp")}


def audit(action: str, *, actor=None, target_type: str = "", target_id="", detail=None, ip: str = "") -> None:
    path = get("AUDIT_SINK", "")
    if not path:
        return
    try:
        import_string(path)(action, actor_id=str(actor.id) if actor else "", actor_name=getattr(actor, "email", "") if actor else "",
                            target_type=target_type, target_id=str(target_id or ""), detail=detail or {}, ip=ip)
    except Exception:
        log.exception("could not write audit entry %s", action)
