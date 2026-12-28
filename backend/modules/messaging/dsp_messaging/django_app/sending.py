"""Sending: a bill to a customer, an offer to everyone who agreed. Fails closed: plan off, channel paused or broken = nothing leaves."""
from dsp_messaging.core import TELEGRAM, WHATSAPP, ChatError, advice, clean_text, invoice_text, mask_number, normalize_number

from . import channels, conf
from .errors import MessagingError
from .models import Optin

MAX_OFFER = 1000
MAX_RECIPIENTS = 200


def _ready(channel: str) -> None:
    channels.need_feature()
    channels.need_channel(channel)
    state = channels.state_of(channels._row(channel))
    if state == "paused":
        raise MessagingError("PAUSED", "This channel is paused. Resume it in Messaging.", 409)
    if state != "connected":
        raise MessagingError("NOT_CONNECTED", "This channel is not connected. Open Messaging to set it up or fix it.", 409)


def _deliver(channel: str, to: str, text: str, kind: str) -> ChatError | None:
    """One message. Returns the error (already logged) or None. Never raises."""
    c = channels.client(channel)
    row = channels._row(channel)
    try:
        if channel == TELEGRAM:
            c.send(to, text)
        else:
            tpl = row.config.get("tpl_offer", "") if kind == "offer" else (row.config.get("tpl_reminder", "") or row.config.get("tpl_invoice", "")) if kind == "reminder" else row.config.get("tpl_invoice", "")
            if tpl:
                c.send_template(to, tpl, row.config.get("tpl_lang", "en"), [text])
            else:
                c.send_text(to, text)
    except ChatError as exc:
        channels.log_send(channel, kind, mask_number(to), exc)
        if exc.ref in channels.AUTH_REFS:
            channels.mark(channel, False, exc)           # the credentials broke: stop and show it
        return exc
    channels.log_send(channel, kind, mask_number(to), None)
    return None


def _fail(exc: ChatError) -> MessagingError:
    hint = advice(exc.code, exc.ref)
    return MessagingError("SEND_FAILED", f"{exc.message} {hint}".strip(), 502)


def send_invoice(actor, invoice_id, channel: str, to: str = "", ip: str = "") -> dict:
    _ready(channel)
    inv = conf.invoice(invoice_id)
    if not inv:
        raise MessagingError("NOT_FOUND", "That bill does not exist.", 404)
    if inv.get("status") == "cancelled":
        raise MessagingError("CANCELLED", "A cancelled bill is not sent.", 409)
    if channel == TELEGRAM:
        phone = normalize_number(to or inv.get("customer_phone") or "", conf.default_country())
        link = Optin.objects.filter(phone=phone, telegram=True).exclude(telegram_chat="").first()
        if link is None:
            raise MessagingError("NO_TELEGRAM_LINK", "This customer has not linked Telegram yet. Give them a link code in Messaging → Customers.", 409)
        dest = link.telegram_chat
    else:
        dest = normalize_number(to or inv.get("customer_phone") or "", conf.default_country())
        if not 11 <= len(dest) <= 15:
            raise MessagingError("NO_NUMBER", "There is no WhatsApp number for this customer. Type one.", 400, {"to": "Enter the customer's number."})
    err = _deliver(channel, dest, invoice_text(inv), "invoice")
    if err:
        raise _fail(err)
    conf.audit("messaging.invoice", actor=actor, target_type="invoice", target_id=inv["id"], detail={"channel": channel}, ip=ip)
    return {"ok": True, "channel": channel}


def send_offer(actor, text: str, chan_list: list[str], ip: str = "") -> dict:
    """The same text to every customer who agreed to that channel. Returns counts."""
    text = clean_text(text, MAX_OFFER)
    if not text:
        raise MessagingError("EMPTY", "Write the offer first.", 400, {"text": "Write the message."})
    wanted = [c for c in dict.fromkeys(chan_list) if c in (WHATSAPP, TELEGRAM)]
    if not wanted:
        raise MessagingError("NO_CHANNEL", "Choose WhatsApp, Telegram or both.", 400)
    for c in wanted:
        _ready(c)
    result = {"sent": 0, "failed": 0, "skipped": 0, "by_channel": {}}
    for c in wanted:
        people = Optin.objects.filter(whatsapp=True) if c == WHATSAPP else Optin.objects.filter(telegram=True).exclude(telegram_chat="")
        people = list(people.order_by("phone")[:MAX_RECIPIENTS + 1])
        result["skipped"] += max(0, len(people) - MAX_RECIPIENTS)
        sent = failed = 0
        for p in people[:MAX_RECIPIENTS]:
            if channels.state_of(channels._row(c)) != "connected":     # a bad token stops the rest at once
                failed += 1
                continue
            err = _deliver(c, p.phone if c == WHATSAPP else p.telegram_chat, text, "offer")
            sent, failed = (sent + 1, failed) if err is None else (sent, failed + 1)
        result["by_channel"][c] = {"sent": sent, "failed": failed}
        result["sent"] += sent
        result["failed"] += failed
    conf.audit("messaging.offer", actor=actor, detail={"sent": result["sent"], "failed": result["failed"]}, ip=ip)
    return result
