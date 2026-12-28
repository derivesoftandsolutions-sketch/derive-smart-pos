"""Reads the host's SALES_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_sales")


def get(name: str, default=None):
    return getattr(settings, f"SALES_{name}", default)


def audit(action: str, *, actor=None, target_type: str = "", target_id="", detail=None, ip: str = "") -> None:
    """Best effort: a broken audit log must never stop the shop from working."""
    path = get("AUDIT_SINK", "")
    if not path:
        return
    try:
        import_string(path)(
            action, actor_id=str(actor.id) if actor else "", actor_name=getattr(actor, "email", "") if actor else "",
            target_type=target_type, target_id=str(target_id or ""), detail=detail or {}, ip=ip,
        )
    except Exception:
        log.exception("could not write audit entry %s", action)


def shared_prefix() -> str:
    """Letters the shop wants at the start of every code (the host decides, from Store Settings). Empty: the module's own prefix is used."""
    path = get("SHARED_PREFIX", "")
    if not path:
        return ""
    try:
        return str(import_string(path)() or "")
    except Exception:
        log.exception("shared prefix lookup failed")
        return ""


def counter(request) -> tuple[str, str] | None:
    """(id, name) of the billing counter this request came from, or None. The host decides (it knows the paired devices)."""
    path = get("COUNTER", "")
    if not path or request is None:
        return None
    try:
        return import_string(path)(request)
    except Exception:
        log.exception("counter lookup failed")
        return None


def loyalty():
    """The host's loyalty hooks (quote, settle, reverse), or None when the shop has no loyalty module."""
    path = get("LOYALTY", "")
    if not path:
        return None
    try:
        from importlib import import_module
        return import_module(path)
    except Exception:
        log.exception("loyalty hooks could not be loaded")
        return None


def giftcards():
    """The host's gift card hooks (use, restore, give_back), or None when the shop has no gift card module."""
    path = get("GIFTCARDS", "")
    if not path:
        return None
    try:
        from importlib import import_module
        return import_module(path)
    except Exception:
        log.exception("gift card hooks could not be loaded")
        return None


def billing_gate(request) -> str:
    """The host may stop a bill before it starts (for example: no open cash shift). Returns the reason to show, or "" to go ahead."""
    path = get("BILLING_GATE", "")
    if not path or request is None:
        return ""
    try:
        return str(import_string(path)(request) or "")
    except Exception:
        log.exception("billing gate failed")
        return ""


def feature_allowed(key: str) -> bool:
    """Does the plan include this feature? The host decides through SALES_FEATURE_CHECK. No check set: allowed."""
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)(key))
    except Exception:
        log.exception("feature check failed for %s", key)
        return False
