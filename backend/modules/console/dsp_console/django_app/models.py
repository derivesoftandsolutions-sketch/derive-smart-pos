import uuid

from django.db import models


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=200, blank=True, default="")


class Plan(models.Model):
    code = models.SlugField(max_length=24, unique=True)
    name = models.CharField(max_length=60)
    price_paise = models.BigIntegerField(default=0)
    months = models.PositiveIntegerField(default=12)         # how long one purchase lasts
    features = models.TextField(default="[]")                # JSON list of feature keys
    is_active = models.BooleanField(default=True)            # a plan nobody may buy any more is hidden, never deleted
    sort = models.PositiveIntegerField(default=0)


class Shop(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    owner_name = models.CharField(max_length=80, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    email = models.CharField(max_length=120, blank=True, default="")
    city = models.CharField(max_length=60, blank=True, default="")
    note = models.CharField(max_length=300, blank=True, default="")
    activation_key = models.CharField(max_length=20, unique=True)
    install_id = models.CharField(max_length=40, blank=True, default="")      # the one computer this key is tied to
    bound_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    app_version = models.CharField(max_length=20, blank=True, default="")
    stats = models.TextField(default="{}")
    suspended = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Subscription(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="+")
    starts_on = models.DateField()
    ends_on = models.DateField()
    extra_features = models.TextField(default="[]")          # features given on top of the plan for this shop
    cancelled = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class Payment(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="payments")
    subscription = models.ForeignKey(Subscription, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    amount_paise = models.BigIntegerField()
    method = models.CharField(max_length=10, default="upi")
    reference = models.CharField(max_length=60, blank=True, default="")
    paid_on = models.DateField()
    note = models.CharField(max_length=200, blank=True, default="")
    recorded_by = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class Notice(models.Model):
    title = models.CharField(max_length=80)
    body = models.TextField()
    kind = models.CharField(max_length=12, default="info")   # info | renewal | offer | maintenance
    audience = models.CharField(max_length=8, default="all")  # all | plan | shops | state
    audience_value = models.TextField(blank=True, default="")  # plan code, a state name, or JSON list of shop ids
    expires_on = models.DateField(null=True, blank=True)
    ended = models.BooleanField(default=False)
    created_by = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class NoticeState(models.Model):
    notice = models.ForeignKey(Notice, on_delete=models.CASCADE, related_name="states")
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="+")
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["notice", "shop"], name="one_state_per_shop")]
