from django.conf import settings

from ..core import VerifyResult, verify_chain
from .models import AuditEntry


def page_max() -> int:
    return int(getattr(settings, "AUDIT_PAGE_MAX", 200))


def verify_all() -> VerifyResult:
    rows = AuditEntry.objects.order_by("seq").iterator(chunk_size=500)
    return verify_chain(r.as_fields() for r in rows)
