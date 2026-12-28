"""Reads the host's RETURNS_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_returns")


def get(name: str, default=None):
    return getattr(settings, f"RETURNS_{name}", default)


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


def loyalty():
    """The host's loyalty hook module (RETURNS_LOYALTY, a dotted module path), or None when loyalty is not wired in."""
    path = get("LOYALTY", "")
    if not path:
        return None
    import importlib
    return importlib.import_module(path)


def giftcards():
    """The host's gift card hooks (RETURNS_GIFTCARDS, a dotted module path), or None when gift cards are not wired in."""
    path = get("GIFTCARDS", "")
    if not path:
        return None
    import importlib
    return importlib.import_module(path)


def feature_allowed(key: str) -> bool:
    """True when the shop's plan includes `key`. No provider set: everything is allowed."""
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)(key))
    except Exception:
        log.exception("feature check failed for %s", key)
        return True
