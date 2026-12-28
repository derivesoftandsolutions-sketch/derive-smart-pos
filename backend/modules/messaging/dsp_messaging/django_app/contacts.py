"""Customers who agreed to get messages, and linking Telegram chats with one-time codes."""
import secrets
from datetime import timedelta

from django.utils import timezone

from dsp_messaging.core import TELEGRAM, ChatError, TelegramClient, normalize_number, private_texts

from . import channels, conf
from .errors import MessagingError
from .models import LinkCode, Optin

CODE_LIFE = timedelta(days=1)


def _phone(raw: str) -> str:
    phone = normalize_number(raw, conf.default_country())
    if not 11 <= len(phone) <= 15:
        raise MessagingError("BAD_NUMBER", "Enter the customer's number with country code.", 400, {"phone": "Not a valid number."})
    return phone


def optin_dict(o: Optin) -> dict:
    return {"phone": o.phone, "name": o.name, "whatsapp": o.whatsapp, "telegram": o.telegram and bool(o.telegram_chat)}


def list_contacts(q: str = "") -> list[dict]:
    """The shop's customers (from the host) merged with what they agreed to."""
    q = q.strip().lower()
    known = {o.phone: o for o in Optin.objects.all()}
    rows, seen = [], set()
    for c in conf.customers(q):
        phone = normalize_number(c.get("phone", ""), conf.default_country())
        if not phone:
            continue
        seen.add(phone)
        o = known.get(phone)
        rows.append({"phone": phone, "name": c.get("name", ""), "whatsapp": bool(o and o.whatsapp), "telegram": bool(o and o.telegram and o.telegram_chat)})
    for phone, o in known.items():
        if phone not in seen and (not q or q in phone or q in o.name.lower()):
            rows.append(optin_dict(o))
    return rows[:200]


def set_optin(actor, phone: str, name: str = "", whatsapp: bool | None = None, telegram: bool | None = None, ip: str = "") -> dict:
    """The shop records that a customer agreed (or no longer agrees) to WhatsApp offers. A Telegram agreement comes only from the customer
    linking their own chat, so here it can only be switched off."""
    channels.need_feature()
    phone = _phone(phone)
    o, _ = Optin.objects.get_or_create(phone=phone)
    if name:
        o.name = name.strip()[:80]
    if whatsapp is not None and whatsapp != o.whatsapp:
        o.whatsapp = whatsapp
        o.whatsapp_by = getattr(actor, "email", "") if whatsapp else ""
        o.whatsapp_at = timezone.now() if whatsapp else None
    if telegram is False:
        o.telegram = False
    o.save()
    conf.audit("messaging.optin", actor=actor, target_type="customer", target_id=phone[-4:], detail={"whatsapp": o.whatsapp, "telegram": o.telegram}, ip=ip)
    return optin_dict(o)


def customer_link_code(actor, phone: str, name: str = "") -> dict:
    channels.need_feature()
    phone = _phone(phone)
    LinkCode.objects.filter(kind="customer", phone=phone).delete()
    code = secrets.token_hex(4).upper()
    LinkCode.objects.create(code=code, kind="customer", phone=phone, name=name.strip()[:80])
    row = channels._row(TELEGRAM)
    return {"code": code, "bot": (row.config.get("bot_username") if row else "") or ""}


def poll_telegram(actor=None) -> dict:
    """Reads what people sent to the shop's bot. A code links a chat; STOP from a linked customer switches their Telegram offers off.
    Returns {"linked": n}. Called while the link dialog is open (and by the Check button)."""
    channels.need_feature()
    row = channels._row(TELEGRAM)
    if row is None or not row.secret or row.paused:
        return {"linked": 0}
    c = channels.client(TELEGRAM)
    assert isinstance(c, TelegramClient)
    cfg = dict(row.config)
    try:
        updates = c.updates(int(cfg.get("offset", 0)))
    except ChatError as exc:
        channels.mark(TELEGRAM, False, exc) if exc.ref in channels.AUTH_REFS else None
        return {"linked": 0}
    linked, owner_linked = 0, False
    for update_id, chat, text, first in private_texts(updates):
        cfg["offset"] = max(int(cfg.get("offset", 0)), update_id + 1)
        word = text.split()[-1].upper() if text.split() else ""
        if word == "STOP":
            Optin.objects.filter(telegram_chat=chat).update(telegram=False)
            _say(c, chat, "You will not get offers any more. Send your code again to join.")
            continue
        code = LinkCode.objects.filter(code=word).first()
        if code is None or timezone.now() - code.created_at > CODE_LIFE:
            continue
        if code.kind == "owner":
            cfg["owner_chat"] = chat
            owner_linked = True
            code.delete()
        else:
            o, _ = Optin.objects.get_or_create(phone=code.phone)
            o.telegram_chat, o.telegram = chat, True
            o.name = o.name or code.name or first
            o.save()
            code.delete()
            _say(c, chat, "Linked. You will get bills and offers here. Send STOP to stop offers.")
        linked += 1
    row.config = cfg
    row.save()
    if owner_linked:
        channels.check(actor, TELEGRAM)
    return {"linked": linked}


def _say(c: TelegramClient, chat: str, text: str) -> None:
    try:
        c.send(chat, text)
    except ChatError:
        pass
