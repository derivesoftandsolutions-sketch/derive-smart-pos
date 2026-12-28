"""Reminders about money owed (udhaar). A reminder is about the customer's own account, so it goes to the number on file like a bill does;
it is never sent twice in one day, and Telegram needs the customer to have linked their chat."""
from datetime import timedelta

from django.utils import timezone

from dsp_messaging.core import TELEGRAM, WHATSAPP, normalize_number, reminder_text

from . import channels, conf
from .errors import MessagingError
from .models import Optin, Reminder
from .sending import MAX_RECIPIENTS, _deliver, _ready

COOLDOWN = timedelta(hours=24)


def list_dues() -> list[dict]:
    """Customers who owe money, with what we can reach them on and when they were last reminded."""
    since = timezone.now() - COOLDOWN
    recent = {r.phone: r.at for r in Reminder.objects.filter(at__gte=since).order_by("at")}
    linked = {o.phone: o.telegram_chat for o in Optin.objects.filter(telegram=True).exclude(telegram_chat="")}
    out = []
    for d in conf.dues():
        phone = normalize_number(d.get("phone", ""), conf.default_country())
        if not 11 <= len(phone) <= 15 or int(d.get("due_paise") or 0) <= 0:
            continue
        out.append({"phone": phone, "name": d.get("name", ""), "due_paise": int(d["due_paise"]), "telegram": phone in linked,
                    "reminded_at": recent[phone].isoformat() if phone in recent else None})
    return sorted(out, key=lambda r: -r["due_paise"])[:500]


def send_reminders(actor, chan_list: list[str], phones: list[str] | None = None, ip: str = "") -> dict:
    """One reminder per customer per channel. `phones` limits it to the ticked customers; None means everyone who owes."""
    wanted = [c for c in dict.fromkeys(chan_list) if c in (WHATSAPP, TELEGRAM)]
    if not wanted:
        raise MessagingError("NO_CHANNEL", "Choose WhatsApp, Telegram or both.", 400)
    for c in wanted:
        _ready(c)
    shop = str(conf.shop().get("name", ""))
    pick = {normalize_number(p, conf.default_country()) for p in phones} if phones is not None else None
    rows = [r for r in list_dues() if pick is None or r["phone"] in pick][:MAX_RECIPIENTS]
    linked = {o.phone: o.telegram_chat for o in Optin.objects.filter(telegram=True).exclude(telegram_chat="")}
    result = {"sent": 0, "failed": 0, "skipped_recent": 0, "skipped_unreachable": 0, "by_channel": {}}
    for r in rows:
        if r["reminded_at"]:
            result["skipped_recent"] += 1
            continue
        text = reminder_text(r["name"], shop, r["due_paise"])
        delivered = False
        for c in wanted:
            dest = r["phone"] if c == WHATSAPP else linked.get(r["phone"])
            if not dest:
                continue
            if channels.state_of(channels._row(c)) != "connected":      # a dead token stops the rest at once
                result["failed"] += 1
                continue
            err = _deliver(c, dest, text, "reminder")
            stats = result["by_channel"].setdefault(c, {"sent": 0, "failed": 0})
            stats["failed" if err else "sent"] += 1
            result["failed" if err else "sent"] += 1
            delivered = delivered or err is None
        if delivered:
            Reminder.objects.create(phone=r["phone"], channel=",".join(wanted))
        elif not any((r["phone"] if c == WHATSAPP else linked.get(r["phone"])) for c in wanted):
            result["skipped_unreachable"] += 1
    conf.audit("messaging.reminders", actor=actor, detail={"sent": result["sent"], "failed": result["failed"]}, ip=ip)
    return result
