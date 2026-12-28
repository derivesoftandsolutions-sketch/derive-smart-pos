"""Reads the host's REPORTS_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_reports")


def get(name: str, default=None):
    return getattr(settings, f"REPORTS_{name}", default)


def feature_allowed(key: str) -> bool:
    """Does the plan include this feature? The host decides through REPORTS_FEATURE_CHECK. No check set: allowed."""
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)(key))
    except Exception:
        log.exception("feature check failed for %s", key)
        return False
