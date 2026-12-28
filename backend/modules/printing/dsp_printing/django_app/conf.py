"""Reads the host's PRINTING_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_printing")


def get(name: str, default=None):
    return getattr(settings, f"PRINTING_{name}", default)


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
