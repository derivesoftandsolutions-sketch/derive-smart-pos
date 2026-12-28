"""Reads the host's LICENCE_* settings. The module imports nothing from the host.

LICENCE_PUBLIC_KEY   the developer's public key (base64). Without it a licence cannot be trusted.
LICENCE_CONTROL_URL  the developer's server, like https://control.example.com
LICENCE_REQUIRED     True: without a valid licence the paid features stay locked. False (default): a shop with no licence at all keeps everything (own use, testing).
LICENCE_STATS        optional "module.path" with stats() -> dict of small numbers to tell the developer (bills_30d, users ...)
LICENCE_VERSION      the app version text
LICENCE_AUDIT_SINK   optional"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_licence")


def get(name: str, default=None):
    return getattr(settings, f"LICENCE_{name}", default)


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


def stats() -> dict:
    path = get("STATS", "")
    if not path:
        return {}
    try:
        return dict(import_string(path + ".stats")())
    except Exception:
        log.exception("could not collect stats")
        return {}
