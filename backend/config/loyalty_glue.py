"""The sales module's loyalty hooks, wired to the loyalty module. Sales never imports loyalty; it asks these three functions.
Each one does nothing when loyalty is not installed or not switched on."""
from django.conf import settings


def _on() -> bool:
    return "dsp_loyalty.django_app" in settings.INSTALLED_APPS


def quote(customer_id, points: int, pool_paise: int) -> int:
    """Discount in paise for the points a cashier wants to use. Raises sales' own error with a plain message when they cannot be used."""
    if not points:
        return 0
    from dsp_sales.django_app.service import SalesError
    if not _on():
        raise SalesError("LOYALTY_OFF", "Loyalty points are not switched on.", 409)
    from dsp_loyalty.django_app import service
    try:
        return service.quote(customer_id, points, pool_paise)
    except service.LoyaltyError as exc:
        raise SalesError(exc.code, exc.message, exc.status) from None


def settle(actor, customer_id, invoice_id, number: str, *, redeemed: int, discount_paise: int, total_paise: int) -> dict:
    if not _on():
        return {}
    from dsp_loyalty.django_app import service
    return service.settle(actor, customer_id, invoice_id, number, redeemed=redeemed, discount_paise=discount_paise, total_paise=total_paise)


def reverse(actor, invoice_id, number: str = "") -> None:
    if _on():
        from dsp_loyalty.django_app import service
        service.reverse(actor, invoice_id, number)
