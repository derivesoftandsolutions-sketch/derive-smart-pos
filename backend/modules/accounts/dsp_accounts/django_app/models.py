import uuid

from django.db import models

from ..core import allows, permissions_for
from . import conf


class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.CharField(max_length=254, unique=True)
    display_name = models.CharField(max_length=80)
    role = models.CharField(max_length=16)
    password_hash = models.CharField(max_length=255, blank=True, default="")
    pin_hash = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_owner = models.BooleanField(default=False)
    can_cancel_bill = models.BooleanField(default=False)
    cashier_no = models.PositiveIntegerField(null=True, blank=True, unique=True)  # 1, 2, 3 ... never reused: the 0001 in sam0001@rs.com
    must_change_password = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=True)   # False only for an owner who has signed up but not yet typed the emailed code
    access_requested = models.BooleanField(default=False)   # signed up from the web page and waiting for the owner to approve (is_active stays False until then)
    failed_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # only one owner can ever exist, even if two setup calls arrive at the same moment
            models.UniqueConstraint(fields=["is_owner"], condition=models.Q(is_owner=True), name="one_owner"),
        ]

    def permissions(self) -> frozenset[str]:
        return permissions_for(self.role, {"can_cancel_bill": self.can_cancel_bill}, conf.role_table())

    def can(self, permission: str) -> bool:
        return self.is_active and allows(self.permissions(), permission)


class Session(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sessions")
    token_hash = models.CharField(max_length=64, unique=True)  # only the hash is stored
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    ip = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=200, blank=True, default="")


class EmailCode(models.Model):
    """A one-time code sent by email (verify the address, or reset the password). Only a keyed hash is stored."""
    VERIFY, RESET = "verify", "reset"
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="email_codes")
    purpose = models.CharField(max_length=10)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "purpose", "created_at"], name="acct_code_lookup_idx")]


class EmailLog(models.Model):
    """What was emailed and whether it worked, for support. The body is never stored (it holds the code)."""
    to = models.CharField(max_length=254)
    kind = models.CharField(max_length=30)
    subject = models.CharField(max_length=200)
    ok = models.BooleanField(default=True)
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
