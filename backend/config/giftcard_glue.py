"""The sales and returns modules' gift card hooks, wired to the gift card module. Neither imports it; they ask these functions.
Without the module (or switched off) a gift card cannot pay."""
from django.conf import settings


def _on() -> bool:
    return "dsp_giftcards.django_app" in settings.INSTALLED_APPS


def use(actor, code, amount_paise: int, invoice_id, number: str) -> None:
    from dsp_sales.django_app.service import SalesError
    if not _on():
        raise SalesError("GIFTCARDS_OFF", "Gift cards are not switched on.", 409)
    from dsp_giftcards.django_app import service
    try:
        service.use(actor, code, amount_paise, invoice_id, number)
    except service.GiftError as exc:
        raise SalesError(exc.code, exc.message, exc.status) from None


def restore(actor, invoice_id, number: str) -> None:
    if _on():
        from dsp_giftcards.django_app import service
        service.restore(actor, invoice_id, number)


def give_back(actor, invoice_id, number: str, amount_paise: int) -> None:
    if _on():
        from dsp_giftcards.django_app import service
        service.give_back(actor, invoice_id, number, amount_paise)
