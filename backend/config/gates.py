"""Small bridges the host makes between modules that must not import each other."""
from django.conf import settings


def login_gate(request, user) -> str | None:
    """Accounts asks this on every sign-in. Returns a message to refuse, or None to allow (see dsp_counters)."""
    from dsp_counters.django_app import conf, service
    return service.login_gate(request.COOKIES.get(conf.device_cookie(), ""), user) if "dsp_counters.django_app" in settings.INSTALLED_APPS else None


def chat_people(user) -> list[dict]:
    """Messages asks who a person may write to: every other active person of this shop (never the developer account)."""
    from dsp_accounts.django_app.models import User
    from dsp_accounts.django_app import conf as accounts_conf
    rows = User.objects.filter(is_active=True).exclude(pk=user.pk).order_by("role", "display_name")
    if not accounts_conf.developer_mode():
        rows = rows.exclude(role="developer")      # a shop never sees the developer account; while developing, it can chat like anyone
    return [{"id": u.id, "name": u.display_name, "role": u.role} for u in rows]


def messaging_invoice(invoice_id) -> dict | None:
    """Messaging asks for a bill (with its lines) to turn into a message."""
    from dsp_sales.django_app import service as sales
    inv = sales.get_invoice(invoice_id)
    return sales.invoice_dict(inv) if inv else None


def messaging_customers(q: str) -> list[dict]:
    """Messaging lists the shop's customers who have a phone number."""
    from dsp_customers.django_app import service as customers
    rows, _, _ = customers.list_customers(q=q, limit=200)
    return [{"name": c.name, "phone": c.phone} for c in rows if c.phone]


def messaging_shop() -> dict:
    from dsp_store.django_app.models import StoreProfile
    return {"name": StoreProfile.objects.filter(pk=1).values_list("name", flat=True).first() or ""}


def messaging_dues() -> list[dict]:
    """Messaging asks who owes the shop money (udhaar) and can be reached by phone."""
    from dsp_customers.django_app import service as customers
    rows, _, _ = customers.list_customers(due=True, limit=500)
    return [{"name": c.name, "phone": c.phone, "due_paise": c.balance_paise} for c in rows if c.phone and c.balance_paise > 0]


def invoice_counter(request):
    """Sales asks which billing counter this request came from: (id, name) for a paired device, else None."""
    if "dsp_counters.django_app" not in settings.INSTALLED_APPS:
        return None
    from dsp_counters.django_app import conf, service
    c, _ = service.device_counter(request.COOKIES.get(conf.device_cookie(), ""))
    return (str(c.id), c.name) if c else None


def billing_gate(request) -> str:
    """Sales asks before every bill: "" to go ahead, or the reason billing is blocked. Today: the shop may require an open cash shift."""
    user = getattr(request, "dsp_user", None)
    if user is None or "dsp_shifts.django_app" not in settings.INSTALLED_APPS:
        return ""
    from dsp_shifts.django_app import service
    if service.get_settings()["require_shift"] and service.open_shift(user) is None:
        return "Start your shift first: open it with your cash float, then you can bill."
    return ""
