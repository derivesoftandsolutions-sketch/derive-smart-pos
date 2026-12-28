"""Chat logic: who is talked to, sending, reading, unread counts."""
import uuid
from pathlib import Path

from django.db.models import Count, Q
from django.utils import timezone

from ..core import clean_body, preview
from . import conf
from .models import Message

MEDIA_DIR = "chat"


class MessagesError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _uid(value) -> str:
    return str(value)


def _person(user, other_id) -> dict | None:
    return next((p for p in conf.people(user) if _uid(p["id"]) == _uid(other_id)), None)


def message_dict(m: Message, me) -> dict:
    return {"id": str(m.id), "mine": _uid(m.sender_id) == _uid(me.id), "body": m.body, "has_image": bool(m.image_path),
            "created_at": m.created_at.isoformat(), "read": m.read_at is not None}


def conversations(user) -> list[dict]:
    """Every person this user may write to, with the unread count and the last message. People already talked to come first."""
    people = conf.people(user)
    ids = [p["id"] for p in people]
    rows = Message.objects.filter(Q(sender_id=user.id, recipient_id__in=ids) | Q(recipient_id=user.id, sender_id__in=ids))
    unread = {str(r["sender_id"]): r["n"] for r in Message.objects.filter(recipient_id=user.id, read_at__isnull=True).values("sender_id").annotate(n=Count("id"))}
    last: dict[str, Message] = {}
    for m in rows.order_by("-created_at")[:2000]:
        other = m.recipient_id if _uid(m.sender_id) == _uid(user.id) else m.sender_id
        last.setdefault(_uid(other), m)
    out = []
    for p in people:
        m = last.get(_uid(p["id"]))
        out.append({"id": _uid(p["id"]), "name": p["name"], "role": p.get("role", ""), "unread": unread.get(_uid(p["id"]), 0),
                    "last": preview(m.body, bool(m.image_path)) if m else "", "last_at": m.created_at.isoformat() if m else None,
                    "last_mine": bool(m and _uid(m.sender_id) == _uid(user.id))})
    out.sort(key=lambda c: c["name"].lower())
    talked = sorted((c for c in out if c["last_at"]), key=lambda c: c["last_at"], reverse=True)
    out = talked + [c for c in out if not c["last_at"]]
    return out


def unread_total(user) -> int:
    return Message.objects.filter(recipient_id=user.id, read_at__isnull=True).count()


def thread(user, other_id, mark_read: bool = True) -> dict:
    person = _person(user, other_id)
    if person is None:
        raise MessagesError("NOT_FOUND", "You cannot message that person.", 404)
    qs = Message.objects.filter(Q(sender_id=user.id, recipient_id=other_id) | Q(sender_id=other_id, recipient_id=user.id)).order_by("-created_at")
    rows = list(qs[:200])[::-1]
    if mark_read:
        Message.objects.filter(sender_id=other_id, recipient_id=user.id, read_at__isnull=True).update(read_at=timezone.now())
    return {"person": {"id": _uid(person["id"]), "name": person["name"], "role": person.get("role", "")}, "messages": [message_dict(m, user) for m in rows]}


def send(user, other_id, body, upload=None) -> Message:
    if _person(user, other_id) is None:
        raise MessagesError("NOT_FOUND", "You cannot message that person.", 404)
    text = clean_body(body)
    if not text and upload is None:
        raise MessagesError("EMPTY", "Type a message or choose a picture.")
    m = Message(id=uuid.uuid4(), sender_id=user.id, recipient_id=other_id, body=text)
    if upload is not None:
        from dsp_catalog.django_app import images
        try:
            full, thumb = images.process(upload)
        except images.ImageError as exc:
            raise MessagesError(exc.code, exc.message, exc.status) from None
        rel = f"{MEDIA_DIR}/{m.id}.webp"
        root = conf.media_root()
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(full)
        (root / rel.replace(".webp", "_t.webp")).write_bytes(thumb)
        m.image_path = rel
    m.save()
    return m


def image_path(user, message_id, thumb: bool) -> Path | None:
    """Only the two people in the chat may see its pictures."""
    m = Message.objects.filter(pk=message_id).filter(Q(sender_id=user.id) | Q(recipient_id=user.id)).first()
    if m is None or not m.image_path:
        return None
    p = conf.media_root() / (m.image_path.replace(".webp", "_t.webp") if thumb else m.image_path)
    return p if p.is_file() else None
