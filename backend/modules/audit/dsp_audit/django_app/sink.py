"""The one function other modules call to write an audit entry."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..core import GENESIS, entry_hash, scrub_detail
from .models import AuditEntry


def record(action: str, *, actor_id: str = "", actor_name: str = "", target_type: str = "", target_id: str = "",
           detail: dict | None = None, ip: str = "") -> AuditEntry:
    """Append one entry. Raises if it cannot be written (a caller that must not lose the record lets that
    stop the action; a caller that only logs events catches it)."""
    for _ in range(8):  # two writers at once: the loser retries with the next number
        try:
            with transaction.atomic():
                last = AuditEntry.objects.order_by("-seq").first()
                at = timezone.now()
                fields = {
                    "seq": (last.seq + 1) if last else 1,
                    "at": at.isoformat(),
                    "actor_id": str(actor_id or ""), "actor_name": actor_name or "",
                    "action": action, "target_type": target_type or "", "target_id": str(target_id or ""),
                    "detail": scrub_detail(detail or {}), "ip": ip or "",
                }
                prev = last.hash if last else GENESIS
                entry = AuditEntry(**{**fields, "at": at, "prev_hash": prev, "hash": entry_hash(prev, fields)})
                entry.save(force_insert=True)
                return entry
        except IntegrityError:
            continue
    raise RuntimeError("Could not write the audit entry.")
