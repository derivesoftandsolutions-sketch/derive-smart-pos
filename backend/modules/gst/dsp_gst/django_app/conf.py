"""Reads the host's GST_* settings. The module imports nothing from the host.

GST_SOURCE      dotted path of a module with  shop() -> dict,  invoices(start, end) -> list,  notes(start, end) -> list  (shapes in README)
GST_AUDIT_SINK  optional, like the other modules
GST_FEATURE_CHECK  optional, plan feature `gst`"""
import importlib
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_gst")


def get(name: str, default=None):
    return getattr(settings, f"GST_{name}", default)


def source():
    path = get("SOURCE", "")
    return importlib.import_module(path) if path else None


def audit(action: str, *, actor=None, target_type: str = "", target_id="", detail=None, ip: str = "") -> None:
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


def feature_allowed() -> bool:
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)("gst"))
    except Exception:
        log.exception("feature check failed")
        return True
