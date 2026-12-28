import uuid

from django.db import models


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=200, blank=True, default="")


class Meeting(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=80)
    host_id = models.UUIDField()
    host_name = models.CharField(max_length=80)
    status = models.CharField(max_length=8, default="live")      # live | ended
    created_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "-created_at"])]


class Invite(models.Model):
    """One person's place in one meeting. The code is made from `ref` and is never stored."""
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="invites")
    user_id = models.UUIDField()
    user_name = models.CharField(max_length=80)
    label = models.CharField(max_length=40, blank=True, default="")      # what the others see: "Trichy", "Madurai"
    ref = models.CharField(max_length=4, unique=True)
    status = models.CharField(max_length=8, default="issued")     # issued | revoked
    joined_at = models.DateTimeField(null=True, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user_id", "status"])]


class Chat(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="chat")
    peer = models.CharField(max_length=16)
    name = models.CharField(max_length=80)
    text = models.CharField(max_length=1000)
    at = models.DateTimeField(auto_now_add=True)


class Signal(models.Model):
    """A short-lived note between two browsers while they set up a call (WebRTC offer, answer, network candidate)."""
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="signals")
    frm = models.CharField(max_length=16)
    to = models.CharField(max_length=16)
    kind = models.CharField(max_length=8)
    data = models.TextField()
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["meeting", "to", "id"])]
