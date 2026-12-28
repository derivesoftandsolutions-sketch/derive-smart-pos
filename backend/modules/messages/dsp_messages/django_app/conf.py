"""Reads the host's MESSAGES_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_messages")


def get(name: str, default=None):
    return getattr(settings, f"MESSAGES_{name}", default)


def people(user) -> list[dict]:
    """Who this person may write to: [{"id", "name", "role"}], never themselves. The host's MESSAGES_PEOPLE provider decides."""
    path = get("PEOPLE", "")
    if not path:
        return []
    try:
        return [p for p in import_string(path)(user) if str(p["id"]) != str(user.id)]
    except Exception:
        log.exception("messages people provider failed")
        return []


def media_root():
    from dsp_catalog.django_app import conf as catalog_conf   # chat pictures live beside the product pictures
    return catalog_conf.media_root()
