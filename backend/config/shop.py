"""Small bridges between modules that must not import each other."""


def code_prefix() -> str:
    """The shop's code letters (like RS) from Store Settings. Product codes and bill numbers both start with it. Empty: each module uses its own."""
    from dsp_store.django_app.models import StoreProfile
    return StoreProfile.objects.filter(pk=1).values_list("code_prefix", flat=True).first() or ""


def login_domain() -> str:
    """The part after @ in cashier login ids: the shop's code letters (RS -> rs.com), else the first letters of the shop name."""
    from dsp_accounts.core import clean_domain, domain_from_company
    from dsp_store.django_app.models import StoreProfile
    row = StoreProfile.objects.filter(pk=1).values("code_prefix", "name").first() or {}
    return clean_domain(row.get("code_prefix", "")) or domain_from_company(row.get("name", ""))


def brand_name() -> str:
    """The shop's name for the emails (ROOT & SEED PRODUCTS); empty until Store Settings has one."""
    from dsp_store.django_app.models import StoreProfile
    return (StoreProfile.objects.filter(pk=1).values_list("name", flat=True).first() or "").strip()
