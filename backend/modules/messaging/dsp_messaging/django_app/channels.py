"""Saving a shop's credentials, checking them, and the state of each channel (off, connected, needs attention, paused)."""
import secrets

from django.utils import timezone

from dsp_messaging.core import (CHANNELS, TELEGRAM, WHATSAPP, ChatError, TelegramClient, WhatsAppClient, advice, validate_telegram,
                                validate_whatsapp)

from . import conf, vault
from .errors import MessagingError
from .models import Channel, LinkCode, SendLog

# provider errors that mean "the saved credentials no longer work" (the channel stops until fixed); others are about one recipient
AUTH_REFS = {"190", "102", "200", "10", "401", "404", "133010"}
SECRET_FIELDS = ("token",)
HELLO = ("hello_world", "en_US")       # Meta's ready-made template on every new WhatsApp account; used for the setup test message


def locked() -> MessagingError:
    return MessagingError("FEATURE_LOCKED", "Messaging is not included in your plan. Contact us to add it.", 403)


def need_feature() -> None:
    if not conf.feature_allowed():
        raise locked()


def need_channel(channel: str) -> str:
    if channel not in CHANNELS:
        raise MessagingError("BAD_CHANNEL", "Unknown channel.", 404)
    return channel


def _row(channel: str) -> Channel | None:
    return Channel.objects.filter(pk=channel).first()


def _last4(token: str) -> str:
    return f"…{token[-4:]}" if len(token) >= 8 else ""


def state_of(row: Channel | None) -> str:
    if row is None or not row.secret:
        return "off"
    if row.paused:
        return "paused"
    return "connected" if row.connected else "attention"


def channel_dict(channel: str, with_config: bool = True) -> dict:
    row = _row(channel)
    secrets_ = vault.unseal(row.secret) if row else {}
    out = {"channel": channel, "state": state_of(row), "configured": bool(row and row.secret),
           "problem": row.problem if row else "", "advice": advice("NETWORK" if row.problem_ref == "NETWORK" else "", row.problem_ref) if row and row.problem else "",
           "checked_at": row.checked_at.isoformat() if row and row.checked_at else None}
    if row and row.secret and not secrets_:
        out |= {"state": "attention", "problem": "The saved token cannot be read any more. Enter it again.", "advice": ""}
    if with_config:
        cfg = dict(row.config) if row else {}
        cfg.pop("offset", None)
        out["config"] = cfg
        out["token_hint"] = _last4(secrets_.get("token", ""))     # never the token itself
        if channel == TELEGRAM and row and not cfg.get("owner_chat"):
            out["owner_code"] = owner_code()
    return out


def status_all() -> dict:
    return {"enabled": conf.feature_allowed(), "whatsapp": channel_dict(WHATSAPP), "telegram": channel_dict(TELEGRAM),
            "default_country": conf.default_country()}


def summary() -> dict:
    """For the billing screen: whether each channel can send right now. No details."""
    return {"enabled": conf.feature_allowed(), **{c: channel_dict(c, False)["state"] == "connected" for c in CHANNELS}}


# ---- clients ----
def secrets_of(channel: str) -> dict:
    row = _row(channel)
    return vault.unseal(row.secret) if row else {}


def client(channel: str):
    row, sec = _row(channel), secrets_of(channel)
    if row is None or not sec.get("token"):
        raise MessagingError("NOT_SET_UP", "This channel is not set up yet.", 409)
    if channel == TELEGRAM:
        return TelegramClient(sec["token"], conf.transport())
    return WhatsAppClient(sec["token"], row.config.get("phone_id", ""), transport=conf.transport())


def mark(channel: str, ok: bool, err: ChatError | None = None) -> None:
    row = _row(channel)
    if row is None:
        return
    row.connected = ok if ok or (err and err.ref in AUTH_REFS) else row.connected
    row.problem = "" if ok else (err.message if err else "")[:200]
    row.problem_ref = "" if ok or not err else (err.ref or err.code)[:20]
    row.checked_at = timezone.now()
    row.save()


def log_send(channel: str, kind: str, to_masked: str, err: ChatError | None) -> None:
    SendLog.objects.create(channel=channel, kind=kind, to_masked=to_masked, ok=err is None, code=err.code if err else "",
                           ref=err.ref if err else "", error=err.message[:200] if err else "")
    keep = list(SendLog.objects.values_list("id", flat=True)[500:])
    if keep:
        SendLog.objects.filter(id__in=keep).delete()


# ---- saving and checking ----
def save(actor, channel: str, raw: dict, ip: str = "") -> dict:
    """Validates the values, saves them encrypted, then checks them with Meta/Telegram and sends a test message to the owner."""
    need_feature()
    need_channel(channel)
    row = _row(channel)
    old = vault.unseal(row.secret) if row else {}
    raw = {**raw, "token": raw.get("token") or old.get("token", "")}      # a blank token box keeps the saved one
    clean, errors = validate_telegram(raw) if channel == TELEGRAM else validate_whatsapp(raw, conf.default_country())
    if errors:
        raise MessagingError("INVALID", "Please correct the highlighted boxes.", 400, errors)
    cfg = {k: v for k, v in clean.items() if k not in SECRET_FIELDS}
    if channel == TELEGRAM and row:
        cfg["owner_chat"] = row.config.get("owner_chat", "")
        cfg["offset"] = row.config.get("offset", 0)
    row, _ = Channel.objects.update_or_create(channel=channel, defaults={
        "config": cfg, "secret": vault.seal({"token": clean["token"]}), "paused": False, "connected": False, "problem": "", "problem_ref": ""})
    conf.audit("messaging.save", actor=actor, target_type="channel", target_id=channel, ip=ip)       # never the values
    return check(actor, channel)


def check(actor, channel: str) -> dict:
    """Asks Meta/Telegram if the saved values work and sends the owner a test message. Always returns the channel's new state."""
    need_feature()
    need_channel(channel)
    c, row = client(channel), _row(channel)
    cfg = dict(row.config)
    try:
        if channel == TELEGRAM:
            bot = c.me()
            c.forget_webhook()
            cfg["bot_username"] = str(bot.get("username", ""))
            cfg["warnings"] = []
            row.config = cfg
            row.save()
            if not cfg.get("owner_chat"):
                mark(channel, False, ChatError("NEEDS_LINK", "Open your bot in Telegram and send it the code shown below, then press Check.", "link"))
                return channel_dict(channel)
            c.send(cfg["owner_chat"], "derive-pos: Telegram is connected. Setup success.")
        else:
            info = c.phone_info()
            warnings = _template_warnings(c, cfg)
            cfg["display_number"] = str(info.get("display_phone_number", ""))
            cfg["verified_name"] = str(info.get("verified_name", ""))
            cfg["warnings"] = warnings
            row.config = cfg
            row.save()
            _whatsapp_test(c, cfg)
    except ChatError as exc:
        log_send(channel, "test", "", exc)
        mark(channel, False, exc)
        conf.audit("messaging.check_failed", actor=actor, target_type="channel", target_id=channel, detail={"ref": exc.ref or exc.code})
        return channel_dict(channel)
    log_send(channel, "test", "", None)
    mark(channel, True)
    conf.audit("messaging.connected", actor=actor, target_type="channel", target_id=channel)
    return channel_dict(channel)


def _whatsapp_test(c: WhatsAppClient, cfg: dict) -> None:
    to = cfg["owner_to"]
    try:
        c.send_template(to, *HELLO)
    except ChatError as exc:
        if exc.ref != "132001":              # the ready-made template is missing on this account: fall back to plain text
            raise
        c.send_text(to, "derive-pos: WhatsApp is connected. Setup success.")


def _template_warnings(c: WhatsAppClient, cfg: dict) -> list[str]:
    """Proves the Business Account id, and tells the shop when a template it named is not approved (a warning, not a failure)."""
    rows = c.templates(cfg["waba_id"])
    approved = {(r.get("name"), r.get("language")) for r in rows if r.get("status") == "APPROVED"}
    names = {n for n, _ in approved}
    out = []
    for field, label in (("tpl_invoice", "Invoice"), ("tpl_offer", "Offer"), ("tpl_reminder", "Reminder")):
        name = cfg.get(field)
        if name and name not in names:
            out.append(f"{label} template “{name}” is not approved on this account yet.")
        elif name and (name, cfg["tpl_lang"]) not in approved:
            out.append(f"{label} template “{name}” has no approved “{cfg['tpl_lang']}” version.")
    return out


def pause(actor, channel: str, paused: bool, ip: str = "") -> dict:
    need_channel(channel)
    row = _row(channel)
    if row is None or not row.secret:
        raise MessagingError("NOT_SET_UP", "This channel is not set up yet.", 409)
    row.paused = paused
    row.save()
    conf.audit("messaging.pause" if paused else "messaging.resume", actor=actor, target_type="channel", target_id=channel, ip=ip)
    return channel_dict(channel)


def disconnect(actor, channel: str, ip: str = "") -> dict:
    """Deletes the saved credentials. Sending stops at once."""
    need_channel(channel)
    Channel.objects.filter(pk=channel).delete()
    if channel == TELEGRAM:
        LinkCode.objects.filter(kind="owner").delete()
    conf.audit("messaging.disconnect", actor=actor, target_type="channel", target_id=channel, ip=ip)
    return channel_dict(channel)


def owner_code() -> str:
    """The code the owner sends to the bot (kept until used; one per shop)."""
    row = LinkCode.objects.filter(kind="owner").first()
    if row is None:
        row = LinkCode.objects.create(code=secrets.token_hex(4).upper(), kind="owner")
    return row.code
