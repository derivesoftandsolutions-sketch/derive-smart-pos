"""Reads the host's OILMILL_* settings. Optional hooks, like the other modules.

OILMILL_AUDIT_SINK     optional
OILMILL_FEATURE_CHECK  optional, plan feature `oilmill`"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_oilmill")


def get(name: str, default=None):
    return getattr(settings, f"OILMILL_{name}", default)


def audit(action: str, *, actor=None, target_type: str = "", target_id="", detail=None, ip: str = "") -> None:
    path = get("AUDIT_SINK", "")
    if not path:
        return
    try:
        import_string(path)(action, actor_id=str(actor.id) if actor else "", actor_name=getattr(actor, "email", "") if actor else "",
                            target_type=target_type, target_id=str(target_id or ""), detail=detail or {}, ip=ip)
    except Exception:
        log.exception("could not write audit entry %s", action)


def feature_allowed() -> bool:
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)("oilmill"))
    except Exception:
        log.exception("feature check failed")
        return True
