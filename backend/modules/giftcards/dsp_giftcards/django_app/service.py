import datetime as dt
import re

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from ..core import METHODS, RuleError, add_months, clean_amount, clean_code, new_code, show_code
from . import conf
from .models import Card, Entry, Setting


class GiftError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except RuleError as exc:
        raise GiftError(exc.code, str(exc)) from None


DEFAULTS = {"enabled": "0", "validity_months": "12"}


def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    allowed = conf.feature_allowed()
    return {"allowed": allowed, "enabled": m["enabled"] == "1" and allowed, "validity_months": int(m["validity_months"])}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    if not conf.feature_allowed():
        raise GiftError("FEATURE_LOCKED", "Gift cards are not included in your plan.", 403)
    before, put = get_settings(), {}
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise GiftError("BAD_VALUE", "On or off.")
        put["enabled"] = "1" if data["enabled"] else "0"
    if "validity_months" in data:
        v = data["validity_months"]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 120:
            raise GiftError("BAD_VALUE", "Valid for 0 (never ends) to 120 months.")
        put["validity_months"] = str(v)
    for k, v in put.items():
        Setting.objects.update_or_create(key=k, defaults={"value": v})
    after = get_settings()
    if put:
        conf.audit("giftcards.settings_changed", actor=actor, target_type="giftcards", detail={"before": before, "after": after}, ip=ip)
    return after


def _need_on():
    if not get_settings()["enabled"]:
        raise GiftError("OFF", "Gift cards are not switched on.", 409)


def state_of(c: Card, today: dt.date | None = None) -> str:
    if c.status == "void":
        return "void"
    if c.expires_on and c.expires_on < (today or timezone.localdate()):
        return "expired"
    return "empty" if c.balance_paise == 0 else "active"


def card_dict(c: Card) -> dict:
    return {"id": str(c.id), "code": c.code, "show_code": show_code(c.code), "initial_paise": c.initial_paise, "balance_paise": c.balance_paise, "state": state_of(c),
            "expires_on": c.expires_on.isoformat() if c.expires_on else None, "buyer_name": c.buyer_name, "buyer_phone": c.buyer_phone, "note": c.note,
            "issued_by": c.issued_by, "issued_at": c.issued_at.isoformat()}


def entry_dict(e: Entry) -> dict:
    return {"id": e.id, "kind": e.kind, "amount_paise": e.amount_paise, "method": e.method, "invoice_id": str(e.invoice_id) if e.invoice_id else None, "ref": e.ref,
            "note": e.note, "by": e.by, "at": e.at.isoformat()}


def _add(card: Card, kind: str, amount: int, *, actor=None, method="", invoice_id=None, ref="", note="") -> Entry:
    """Move the balance and write the line together. Call inside a transaction with the card row locked."""
    card.balance_paise += amount
    if card.balance_paise < 0:
        raise GiftError("NOT_ENOUGH", "The gift card does not have that much left.", 409)
    card.save(update_fields=["balance_paise"])
    return Entry.objects.create(card=card, kind=kind, amount_paise=amount, method=method, invoice_id=invoice_id, ref=ref[:40], note=note[:200], by=getattr(actor, "email", "") or "")


def get_card(pk) -> Card | None:
    import uuid
    try:
        return Card.objects.filter(pk=uuid.UUID(str(pk))).first()
    except ValueError:
        return None


def by_code(code) -> Card | None:
    return Card.objects.filter(code=_wrap(clean_code, code)).first()


def lookup(code) -> dict:
    _need_on()
    c = by_code(code)
    if c is None:
        raise GiftError("NOT_FOUND", "There is no gift card with that code.", 404)
    return card_dict(c)


def issue(actor, data: dict, ip: str = "") -> Card:
    """Sell a gift card. The money is taken now (cash, UPI or card) and sits as the shop's liability until the card is spent."""
    _need_on()
    amount = _wrap(clean_amount, data.get("amount_paise"), "The card value")
    method = data.get("method")
    if method not in METHODS:
        raise GiftError("BAD_METHOD", "Choose how it was paid: cash, UPI or card.")
    name = " ".join(str(data.get("buyer_name") or "").split())[:80]
    phone = re.sub(r"[^\d+]", "", str(data.get("buyer_phone") or ""))[:20]
    note = " ".join(str(data.get("note") or "").split())[:200]
    months = get_settings()["validity_months"]
    expires = add_months(timezone.localdate(), months) if months else None
    for _ in range(5):                                           # a clash of two random codes is very unlikely; try again
        try:
            with transaction.atomic():
                c = Card.objects.create(code=new_code(), initial_paise=amount, balance_paise=0, expires_on=expires, buyer_name=name, buyer_phone=phone, note=note,
                                        issued_by=getattr(actor, "email", "") or "")
                _add(c, "issue", amount, actor=actor, method=method, ref=c.code)
            break
        except IntegrityError:
            continue
    else:
        raise GiftError("TRY_AGAIN", "Could not make a card code. Try again.", 500)
    conf.audit("giftcard.issued", actor=actor, target_type="giftcard", target_id=c.id, detail={"amount_paise": amount, "method": method}, ip=ip)
    return c


def list_cards(*, q: str = "", state: str = "", limit: int = 50, offset: int = 0) -> dict:
    qs = Card.objects.all()
    if q:
        qs = qs.filter(Q(code__icontains=re.sub(r"[\s-]", "", q).upper()) | Q(buyer_name__icontains=q) | Q(buyer_phone__icontains=q))
    rows = list(qs)
    if state:
        rows = [c for c in rows if state_of(c) == state]
    owed = sum(c.balance_paise for c in Card.objects.filter(status="active") if state_of(c) == "active")
    return {"cards": [card_dict(c) for c in rows[offset:offset + limit]], "total": len(rows), "outstanding_paise": owed}


def statement(c: Card, limit: int = 100) -> list[Entry]:
    return list(c.entries.all()[:limit])


# ---- spending (called by the sales and returns modules through the host's hooks) ----------------------------------------
def use(actor, code, amount: int, invoice_id, number: str) -> Card:
    """Take `amount` off the card for a bill. Locks the card, so two bills cannot spend the same money. Call inside the bill's transaction."""
    _need_on()
    clean = _wrap(clean_code, code)
    c = Card.objects.select_for_update().filter(code=clean).first()
    if c is None:
        raise GiftError("NOT_FOUND", "There is no gift card with that code.", 404)
    st = state_of(c)
    if st == "void":
        raise GiftError("VOID", "This gift card has been cancelled.", 409)
    if st == "expired":
        raise GiftError("EXPIRED", f"This gift card ended on {c.expires_on:%d %b %Y}.", 409)
    if c.balance_paise < amount:
        raise GiftError("NOT_ENOUGH", f"The gift card has only Rs.{c.balance_paise / 100:.2f} left.", 409)
    _add(c, "use", -amount, actor=actor, invoice_id=invoice_id, ref=number)
    return c


def _net_used(invoice_id) -> tuple[Card | None, int]:
    rows = list(Entry.objects.filter(invoice_id=invoice_id, kind__in=("use", "restore", "give_back")).select_related("card"))
    if not rows:
        return None, 0
    return rows[0].card, -sum(e.amount_paise for e in rows)          # what the bill still holds of the card


def restore(actor, invoice_id, number: str) -> None:
    """A cancelled bill gives back everything it still holds of the card (what part-returns already gave back is not given twice)."""
    c, held = _net_used(invoice_id)
    if c is None or held <= 0:
        return
    c = Card.objects.select_for_update().get(pk=c.pk)
    _add(c, "restore", held, actor=actor, invoice_id=invoice_id, ref=number, note="Bill cancelled")


def give_back(actor, invoice_id, number: str, amount: int) -> None:
    """Goods returned from a bill paid with the card: that part goes back onto the card."""
    c, held = _net_used(invoice_id)
    if c is None:
        raise GiftError("NOT_FOUND", "The gift card of this bill was not found.", 404)
    c = Card.objects.select_for_update().get(pk=c.pk)
    _add(c, "give_back", min(amount, held) if held else amount, actor=actor, invoice_id=invoice_id, ref=number, note="Goods returned")


# ---- manager tools ----------------------------------------------------------------------------------------------------
def void(actor, c: Card, data: dict, ip: str = "") -> Card:
    """Cancel a card (sold by mistake, lost). What is left can be handed back as money (cash, UPI or card), or not."""
    method = data.get("refund_method") or ""
    if method and method not in METHODS:
        raise GiftError("BAD_METHOD", "Refund by cash, UPI or card, or leave it empty.")
    reason = " ".join(str(data.get("reason") or "").split())
    if not 3 <= len(reason) <= 200:
        raise GiftError("BAD_REASON", "Write why it is cancelled (3 to 200 characters).")
    with transaction.atomic():
        c = Card.objects.select_for_update().get(pk=c.pk)
        if c.status == "void":
            raise GiftError("ALREADY_VOID", "This gift card is already cancelled.", 409)
        left = c.balance_paise
        if left:
            _add(c, "void", -left, actor=actor, method=method, note=reason)
        else:
            Entry.objects.create(card=c, kind="void", amount_paise=0, note=reason[:200], by=getattr(actor, "email", "") or "")
        c.status = "void"
        c.save(update_fields=["status"])
    conf.audit("giftcard.void", actor=actor, target_type="giftcard", target_id=c.id, detail={"left_paise": left, "refund_method": method, "reason": reason}, ip=ip)
    return c


def adjust(actor, c: Card, data: dict, ip: str = "") -> Card:
    amount = _wrap(clean_amount, data.get("amount_paise"), "The change", signed=True)
    note = " ".join(str(data.get("note") or "").split())
    if not 3 <= len(note) <= 200:
        raise GiftError("BAD_NOTE", "Write why the balance changes (3 to 200 characters).")
    with transaction.atomic():
        c = Card.objects.select_for_update().get(pk=c.pk)
        if c.status == "void":
            raise GiftError("VOID", "This gift card is cancelled.", 409)
        _add(c, "adjust", amount, actor=actor, note=note)
    conf.audit("giftcard.adjusted", actor=actor, target_type="giftcard", target_id=c.id, detail={"amount_paise": amount, "note": note}, ip=ip)
    return c


def extend(actor, c: Card, expires_on: str, ip: str = "") -> Card:
    try:
        day = dt.date.fromisoformat(str(expires_on))
    except ValueError:
        raise GiftError("BAD_DATE", "Choose the new end date.") from None
    c.expires_on = day
    c.save(update_fields=["expires_on"])
    conf.audit("giftcard.extended", actor=actor, target_type="giftcard", target_id=c.id, detail={"expires_on": day.isoformat()}, ip=ip)
    return c
