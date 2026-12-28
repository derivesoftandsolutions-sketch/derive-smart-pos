"""What the shop tells the developer's server about itself: a few small numbers, never names, amounts or customers."""
from datetime import timedelta

from django.utils import timezone


def stats() -> dict:
    from dsp_accounts.django_app.models import User
    from dsp_catalog.django_app.models import Product
    from dsp_sales.django_app.models import Invoice
    since = timezone.now() - timedelta(days=30)
    last = Invoice.objects.order_by("-created_at").values_list("created_at", flat=True).first()
    return {"bills_30d": Invoice.objects.filter(created_at__gte=since).exclude(status="cancelled").count(),
            "users": User.objects.filter(is_active=True).exclude(role="developer").count(), "products": Product.objects.count(),
            "last_bill": last.date().isoformat() if last else ""}
