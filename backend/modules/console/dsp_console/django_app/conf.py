"""Reads the host's CONSOLE_* settings. The module imports nothing from the host.

CONSOLE_AUDIT_SINK   optional
CONSOLE_KEY_FILE     where the licence signing key lives (made on first use; keep it safe and backed up: losing it means re-licensing every shop)"""
import logging
from pathlib import Path

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_console")


def get(name: str, default=None):
    return getattr(settings, f"CONSOLE_{name}", default)


def key_file() -> Path:
    return Path(get("KEY_FILE", "") or (Path(settings.BASE_DIR) / "data" / "licence-signing.key"))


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
