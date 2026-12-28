import json
import secrets
import uuid
from datetime import timedelta

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from dsp_meetings.core import (HOURS_OPEN, MAX_PEOPLE, MAX_SIGNAL, MAX_TRIES, PRESENT_SECONDS, SIGNAL_KINDS, WINDOW, check_code, clean_text, clean_title, make_code,
                               new_ref, split_code)

from . import conf
from .models import Chat, Invite, Meeting, Setting, Signal


class MeetingError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _locked():
    if not conf.feature_allowed():
        raise MeetingError("FEATURE_LOCKED", "Meetings are not included in your plan.", 402)


# ---- settings ----
def get_settings() -> dict:
    row = Setting.objects.filter(pk="enabled").first()
    return {"allowed": conf.feature_allowed(), "enabled": bool(row and row.value == "1")}


def _on():
    _locked()
    if not get_settings()["enabled"]:
        raise MeetingError("MEETINGS_OFF", "Meetings are not switched on.", 409)


def update_settings(actor, data: dict, ip: str = "") -> dict:
    _locked()
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise MeetingError("BAD_VALUE", "Choose on or off.")
        Setting.objects.update_or_create(key="enabled", defaults={"value": "1" if data["enabled"] else "0"})
        conf.audit("meetings.settings", actor=actor, detail={"enabled": data["enabled"]}, ip=ip)
    return get_settings()


# ---- helpers ----
def _expire(m: Meeting) -> Meeting:
    if m.status == "live" and m.created_at < timezone.now() - timedelta(hours=HOURS_OPEN):
        m.status, m.ended_at = "ended", timezone.now()
        m.save(update_fields=["status", "ended_at"])
    return m


def _meeting(pk) -> Meeting:
    try:
        m = Meeting.objects.filter(pk=pk).first()
    except (ValueError, TypeError):
        m = None
    if m is None:
        raise MeetingError("NOT_FOUND", "No such meeting.", 404)
    return _expire(m)


def _code(inv: Invite) -> str:
    return make_code(conf.secret(), inv.ref, str(inv.meeting_id), str(inv.user_id))


def _present(ts) -> bool:
    return bool(ts and ts > timezone.now() - timedelta(seconds=PRESENT_SECONDS))


def invite_dict(inv: Invite, with_code: bool) -> dict:
    d = {"id": inv.pk, "peer": f"i{inv.pk}", "user_id": str(inv.user_id), "name": inv.label or inv.user_name, "user_name": inv.user_name, "status": inv.status,
         "joined": inv.joined_at is not None, "present": inv.status == "issued" and _present(inv.last_seen)}
    if with_code and inv.status == "issued":
        d["code"] = _code(inv)
    return d


def meeting_dict(m: Meeting, *, with_codes: bool = False) -> dict:
    invs = list(m.invites.all().order_by("id"))
    return {"id": str(m.id), "title": m.title, "host_name": m.host_name, "status": m.status, "created_at": m.created_at.isoformat(),
            "ended_at": m.ended_at.isoformat() if m.ended_at else None, "invites": [invite_dict(i, with_codes) for i in invs]}


def _who(user, m: Meeting) -> tuple[str, str, Invite | None]:
    """(peer id, name, invitation) of the signed-in person in this meeting; refuses a stranger or someone sent away."""
    if user is not None and str(user.id) == str(m.host_id):
        return "host", m.host_name, None
    inv = Invite.objects.filter(meeting=m, user_id=getattr(user, "id", None), status="issued").first() if user is not None else None
    if inv is None:
        raise MeetingError("NOT_INVITED", "You are not in this meeting.", 403)
    return f"i{inv.pk}", inv.label or inv.user_name, inv


# ---- the host ----
def people() -> list[dict]:
    _locked()
    return [{"id": str(p["id"]), "name": p["name"], "email": p.get("email", "")} for p in conf.people()]


def _add_invite(actor, m: Meeting, person: dict, label: str) -> Invite:
    for _ in range(20):
        ref = new_ref(secrets.choice)
        if not Invite.objects.filter(ref=ref).exists():
            break
    else:
        raise MeetingError("BUSY", "Could not make a code. Try again.", 503)
    inv = Invite.objects.create(meeting=m, user_id=person["id"], user_name=person["name"][:80], label=clean_text(label, 40), ref=ref)
    conf.notify(actor, person["id"], f"Meeting \"{m.title}\" is on. Your own join code: {_code(inv)}\nOpen Meetings, type this code and press Join. It works only for you. Do not forward it.")
    return inv


def create_meeting(actor, data: dict, ip: str = "") -> Meeting:
    _on()
    title = clean_title(data.get("title"))
    if len(title) < 2:
        raise MeetingError("BAD_TITLE", "Give the meeting a name.")
    asked = data.get("invitees")
    if not isinstance(asked, list) or not asked:
        raise MeetingError("NO_ONE", "Choose who to invite.")
    if len(asked) > MAX_PEOPLE - 1:
        raise MeetingError("TOO_MANY", f"A meeting holds {MAX_PEOPLE} people including you.")
    known = {str(p["id"]): p for p in conf.people()}
    chosen = []
    for a in asked:
        uid = str(a.get("user_id", "")) if isinstance(a, dict) else ""
        if uid not in known:
            raise MeetingError("BAD_PERSON", "One of the people you chose cannot be invited.")
        if uid not in [c[0] for c in chosen]:
            chosen.append((uid, a.get("label", "")))
    with transaction.atomic():
        m = Meeting.objects.create(title=title, host_id=actor.id, host_name=actor.display_name)
        for uid, label in chosen:
            _add_invite(actor, m, known[uid], label)
    conf.audit("meetings.create", actor=actor, target_type="meeting", target_id=m.id, detail={"title": title, "people": len(chosen)}, ip=ip)
    return m


def list_for(user) -> list[dict]:
    qs = Meeting.objects.order_by("-created_at")[:30]
    return [meeting_dict(_expire(m), with_codes=True) for m in qs]


def get_meeting(pk) -> dict:
    return meeting_dict(_meeting(pk), with_codes=True)


def end_meeting(actor, pk, ip: str = "") -> Meeting:
    m = _meeting(pk)
    if m.status == "live":
        m.status, m.ended_at = "ended", timezone.now()
        m.save(update_fields=["status", "ended_at"])
        Signal.objects.filter(meeting=m).delete()
        conf.audit("meetings.end", actor=actor, target_type="meeting", target_id=m.id, ip=ip)
    return m


def add_person(actor, pk, data: dict, ip: str = "") -> Invite:
    m = _meeting(pk)
    if m.status != "live":
        raise MeetingError("ENDED", "This meeting has ended.", 409)
    known = {str(p["id"]): p for p in conf.people()}
    uid = str(data.get("user_id", ""))
    if uid not in known:
        raise MeetingError("BAD_PERSON", "That person cannot be invited.")
    if m.invites.filter(status="issued").count() >= MAX_PEOPLE - 1:
        raise MeetingError("TOO_MANY", f"A meeting holds {MAX_PEOPLE} people including you.")
    m.invites.filter(user_id=uid, status="issued").update(status="revoked")       # a new code replaces the old one
    inv = _add_invite(actor, m, known[uid], data.get("label", ""))
    conf.audit("meetings.invite", actor=actor, target_type="meeting", target_id=m.id, detail={"user": uid}, ip=ip)
    return inv


def revoke(actor, pk, invite_id, ip: str = "") -> Invite:
    m = _meeting(pk)
    inv = m.invites.filter(pk=invite_id).first()
    if inv is None:
        raise MeetingError("NOT_FOUND", "No such invitation.", 404)
    inv.status = "revoked"
    inv.save(update_fields=["status"])
    conf.audit("meetings.revoke", actor=actor, target_type="meeting", target_id=m.id, detail={"user": str(inv.user_id)}, ip=ip)
    return inv


# ---- the invited person ----
def mine(user) -> list[dict]:
    rows = Invite.objects.filter(user_id=user.id, status="issued", meeting__status="live").select_related("meeting").order_by("-id")
    out = []
    for inv in rows:
        if _expire(inv.meeting).status != "live":
            continue
        out.append({"meeting_id": str(inv.meeting_id), "title": inv.meeting.title, "host_name": inv.meeting.host_name, "created_at": inv.meeting.created_at.isoformat(),
                    "code": _code(inv)})
    return out


def _too_many(user) -> bool:
    return (cache.get(f"meet-fail-{user.id}") or 0) >= MAX_TRIES


def _failed(user) -> None:
    key = f"meet-fail-{user.id}"
    cache.set(key, (cache.get(key) or 0) + 1, WINDOW)


def join_with_code(user, code: str) -> dict:
    """A manager types the code they were given. It must be theirs, for a meeting that is still on."""
    _on()
    if _too_many(user):
        raise MeetingError("TOO_MANY_TRIES", "Too many wrong codes. Wait a few minutes and try again.", 429)
    ref, _ = split_code(code)
    inv = Invite.objects.filter(ref=ref).select_related("meeting").first() if ref else None
    if inv is None or str(inv.user_id) != str(user.id) or inv.status != "issued" or not check_code(conf.secret(), code, str(inv.meeting_id), str(inv.user_id)):
        _failed(user)
        raise MeetingError("BAD_CODE", "That code does not match. Check it in your messages.", 403)
    if _expire(inv.meeting).status != "live":
        raise MeetingError("ENDED", "This meeting has ended.", 409)
    cache.delete(f"meet-fail-{user.id}")
    now = timezone.now()
    Invite.objects.filter(pk=inv.pk).update(joined_at=inv.joined_at or now, last_seen=now)
    return enter(user, inv.meeting_id)


def enter(user, pk) -> dict:
    """Walk into the room: the host without a code (it is their meeting); the guest only through join_with_code or a code they were already let in with."""
    _on()
    m = _meeting(pk)
    if m.status != "live":
        raise MeetingError("ENDED", "This meeting has ended.", 409)
    peer, name, inv = _who(user, m)
    if inv is not None and inv.joined_at is None:
        raise MeetingError("CODE_NEEDED", "Type your join code to come in.", 403)
    return {"meeting": {"id": str(m.id), "title": m.title, "host_name": m.host_name}, "me": {"peer": peer, "name": name, "host": peer == "host"}, "ice_servers": conf.ice_servers()}




# ---- inside the room ----
def poll(user, pk, after_signal: int, after_chat: int) -> dict:
    _on()
    m = _meeting(pk)
    try:
        peer, name, inv = _who(user, m)
    except MeetingError:
        return {"status": "removed", "participants": [], "signals": [], "chat": []}
    if m.status != "live":
        return {"status": "ended", "participants": [], "signals": [], "chat": []}
    now = timezone.now()
    if inv is not None:
        Invite.objects.filter(pk=inv.pk).update(last_seen=now, joined_at=inv.joined_at or now)
    else:
        cache.set(f"meet-host-{m.id}", now.timestamp(), 120)
    Signal.objects.filter(meeting=m, at__lt=now - timedelta(minutes=3)).delete()
    sigs = Signal.objects.filter(meeting=m, to=peer, id__gt=after_signal).order_by("id")[:200]
    chat = Chat.objects.filter(meeting=m, id__gt=after_chat).order_by("id")[:200]
    host_seen = cache.get(f"meet-host-{m.id}")
    people = [{"peer": "host", "name": m.host_name, "host": True, "present": peer == "host" or bool(host_seen and host_seen > now.timestamp() - PRESENT_SECONDS)}]
    for i in m.invites.filter(status="issued").order_by("id"):
        people.append({"peer": f"i{i.pk}", "name": i.label or i.user_name, "host": False, "present": i.pk == getattr(inv, "pk", None) or _present(i.last_seen)})
    return {"status": "live", "me": peer, "participants": people,
            "signals": [{"id": s.id, "from": s.frm, "kind": s.kind, "data": json.loads(s.data)} for s in sigs],
            "chat": [{"id": c.id, "peer": c.peer, "name": c.name, "text": c.text, "at": c.at.isoformat()} for c in chat]}


def signal(user, pk, data: dict) -> None:
    _on()
    m = _meeting(pk)
    peer, _, _ = _who(user, m)
    if m.status != "live":
        raise MeetingError("ENDED", "This meeting has ended.", 409)
    to, kind = str(data.get("to", "")), str(data.get("kind", ""))
    if kind not in SIGNAL_KINDS:
        raise MeetingError("BAD_KIND", "Unknown message.")
    valid = {"host"} | {f"i{i.pk}" for i in m.invites.filter(status="issued")}
    if to not in valid or to == peer:
        raise MeetingError("BAD_PEER", "No such person in this meeting.")
    raw = json.dumps(data.get("data"), separators=(",", ":"))
    if len(raw) > MAX_SIGNAL:
        raise MeetingError("TOO_BIG", "That message is too large.")
    Signal.objects.create(meeting=m, frm=peer, to=to, kind=kind, data=raw)


def say(user, pk, text: str) -> Chat:
    _on()
    m = _meeting(pk)
    peer, name, _ = _who(user, m)
    if m.status != "live":
        raise MeetingError("ENDED", "This meeting has ended.", 409)
    t = clean_text(text)
    if not t:
        raise MeetingError("EMPTY", "Type a message.")
    return Chat.objects.create(meeting=m, peer=peer, name=name, text=t)
