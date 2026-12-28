"""Help and paid-setup requests from the shop to us. Always available, even when the plan does not include messaging."""
import re

from django.core.mail import send_mail

from dsp_messaging.core import CHANNELS, advice

from . import channels, conf
from .errors import MessagingError
from .models import SendLog, Ticket


def diagnostics() -> dict:
    """What we would see: the state of each channel and the last failures. Never a token, a message text or a whole number."""
    chans = []
    for c in CHANNELS:
        d = channels.channel_dict(c, False)
        chans.append({"channel": c, "state": d["state"], "problem": d["problem"], "checked_at": d["checked_at"]})
    recent = [{"at": r.at.isoformat(), "channel": r.channel, "kind": r.kind, "to": r.to_masked, "code": r.code, "ref": r.ref, "error": r.error,
               "advice": advice(r.code, r.ref)} for r in SendLog.objects.filter(ok=False)[:10]]
    return {"plan_includes_messaging": conf.feature_allowed(), "channels": chans, "recent_errors": recent}


def contact_options(ticket: Ticket | None = None) -> dict:
    s = conf.support()
    wa = re.sub(r"\D", "", s["whatsapp"])
    return {"email": s["email"], "phone": s["phone"], "whatsapp_link": f"https://wa.me/{wa}" if wa else ""}


def ticket_dict(t: Ticket) -> dict:
    return {"id": str(t.id), "kind": t.kind, "channel": t.channel, "shop": t.shop, "contact_name": t.contact_name, "contact_phone": t.contact_phone,
            "contact_email": t.contact_email, "notes": t.notes, "diagnostics": t.diagnostics, "status": t.status, "emailed": t.emailed,
            "created_at": t.created_at.isoformat()}


def create_ticket(actor, kind: str, data: dict, ip: str = "") -> dict:
    """kind help: a problem (diagnostics attached when the shop agrees). kind setup: please create the Meta app for me (paid)."""
    if kind not in ("help", "setup"):
        raise MessagingError("BAD_KIND", "Unknown request.", 400)
    name = str(data.get("contact_name") or "").strip()[:80]
    phone = str(data.get("contact_phone") or "").strip()[:20]
    email = str(data.get("contact_email") or "").strip()[:254]
    errors = {}
    if not name:
        errors["contact_name"] = "Tell us who to contact."
    if not phone and not email:
        errors["contact_phone"] = "Give a phone number or an email."
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors["contact_email"] = "That email does not look right."
    if errors:
        raise MessagingError("INVALID", "Please correct the highlighted boxes.", 400, errors)
    channel = data.get("channel") if data.get("channel") in CHANNELS else ""
    t = Ticket.objects.create(kind=kind, channel=channel, shop=str(conf.shop().get("name", ""))[:120], contact_name=name, contact_phone=phone,
                              contact_email=email, notes=str(data.get("notes") or "").strip()[:1000],
                              diagnostics=diagnostics() if data.get("include_diagnostics", True) else {})
    t.emailed = _email(t)
    t.save(update_fields=["emailed"])
    conf.audit("messaging.ticket", actor=actor, target_type="ticket", target_id=t.id, detail={"kind": kind}, ip=ip)
    return {"ticket": ticket_dict(t), "contact": contact_options()}


def _email(t: Ticket) -> bool:
    to = conf.support()["email"]
    if not to:
        return False
    d = t.diagnostics
    lines = [f"{'Paid setup request' if t.kind == 'setup' else 'Help request'} from {t.shop or 'a shop'}", f"Channel: {t.channel or '-'}",
             f"Contact: {t.contact_name}  {t.contact_phone}  {t.contact_email}", f"Notes: {t.notes or '-'}", ""]
    for c in d.get("channels", []):
        lines.append(f"{c['channel']}: {c['state']} {c['problem']}")
    for e in d.get("recent_errors", []):
        lines.append(f"  {e['at']} {e['channel']} {e['kind']} to {e['to']} [{e['ref'] or e['code']}] {e['error']}")
    try:
        send_mail(f"[derive-pos] {t.kind} request: {t.shop or t.contact_name}", "\n".join(lines), None, [to], fail_silently=False)
        return True
    except Exception:
        conf.log.exception("could not email the ticket")
        return False


def list_tickets() -> list[dict]:
    return [ticket_dict(t) for t in Ticket.objects.all()[:50]]


def recent_log(limit: int = 50) -> list[dict]:
    return [{"at": r.at.isoformat(), "channel": r.channel, "kind": r.kind, "to": r.to_masked, "ok": r.ok, "error": r.error,
             "advice": advice(r.code, r.ref)} for r in SendLog.objects.all()[:limit]]
