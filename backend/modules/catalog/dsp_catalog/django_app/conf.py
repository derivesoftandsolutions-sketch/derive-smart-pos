"""Reads the host's CATALOG_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_catalog")


def get(name: str, default=None):
    return getattr(settings, f"CATALOG_{name}", default)


def units(*, include_hidden: bool = False) -> dict:
    """unit code -> decimals a quantity may have, read from the masters module (hidden units only when asked)."""
    from dsp_masters.django_app.models import Unit  # catalog needs masters: units, brands and tax rates live there
    rows = Unit.objects.all() if include_hidden else Unit.objects.filter(is_active=True)
    return dict(rows.values_list("code", "decimals"))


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


def media_root():
    """Folder where product pictures are kept (the host sets CATALOG_MEDIA_ROOT)."""
    from pathlib import Path
    root = get("MEDIA_ROOT", "")
    if not root:
        raise RuntimeError("CATALOG_MEDIA_ROOT is not set")
    return Path(root)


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
