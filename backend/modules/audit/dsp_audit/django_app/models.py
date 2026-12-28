import uuid

from django.db import models


class AuditEntry(models.Model):
    """Append only. Rows are never updated or deleted by the app; `audit_verify` finds any other change."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    seq = models.BigIntegerField(unique=True)
    at = models.DateTimeField(db_index=True)
    actor_id = models.CharField(max_length=36, blank=True, default="")
    actor_name = models.CharField(max_length=150, blank=True, default="")
    action = models.CharField(max_length=64, db_index=True)
    target_type = models.CharField(max_length=64, blank=True, default="")
    target_id = models.CharField(max_length=64, blank=True, default="")
    detail = models.JSONField(default=dict, blank=True)
    ip = models.CharField(max_length=64, blank=True, default="")
    prev_hash = models.CharField(max_length=64)
    hash = models.CharField(max_length=64)

    class Meta:
        ordering = ["seq"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Audit entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Audit entries cannot be deleted.")

    def as_fields(self) -> dict:
        return {
            "seq": self.seq, "at": self.at.isoformat(), "actor_id": self.actor_id, "actor_name": self.actor_name,
            "action": self.action, "target_type": self.target_type, "target_id": self.target_id,
            "detail": self.detail, "ip": self.ip, "prev_hash": self.prev_hash, "hash": self.hash,
        }
