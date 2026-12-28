"""Reads the host's COUNTERS_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_counters")


def get(name: str, default=None):
    return getattr(settings, f"COUNTERS_{name}", default)


def device_cookie() -> str:
    return str(get("DEVICE_COOKIE", "dsp_device"))


def cookie_secure() -> bool:
    return bool(get("COOKIE_SECURE", False))


def max_counters() -> int:
    """How many counters the plan allows. The host's COUNTERS_LIMIT_PROVIDER can read the licence; without one, COUNTERS_MAX (default 3)."""
    path = get("LIMIT_PROVIDER", "")
    if path:
        try:
            return int(import_string(path)())
        except Exception:
            log.exception("counters limit provider failed; using the default")
    return int(get("MAX", 3))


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


def feature_allowed(key: str = "counters") -> bool:
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)(key))
    except Exception:
        log.exception("feature check failed for %s", key)
        return False
