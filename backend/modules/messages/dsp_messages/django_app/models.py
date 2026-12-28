import uuid

from django.db import models


class Message(models.Model):
    """One chat message between two people. People are kept by id only, so this module needs no other module's tables."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender_id = models.UUIDField(db_index=True)
    recipient_id = models.UUIDField(db_index=True)
    body = models.CharField(max_length=1000, blank=True, default="")
    image_path = models.CharField(max_length=200, blank=True, default="")   # under the media folder; empty = text only
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["recipient_id", "read_at"])]
        ordering = ["created_at"]
