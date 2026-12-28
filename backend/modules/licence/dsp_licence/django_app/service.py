import json
import urllib.error
import urllib.request
import uuid

from django.core.cache import cache
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from dsp_licence.core import ALWAYS, clean_key, due_for_sync, evaluate, verify

from . import conf
from .models import Notice, State


class LicenceError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _state() -> State:
    s = State.objects.filter(pk=1).first()
    if s is None:
        s = State.objects.create(pk=1, install_id=uuid.uuid4().hex)
    return s


def _payload(s: State) -> dict | None:
    """The saved licence, only if its signature is good and it is meant for this computer."""
    if not s.payload:
        return None
    try:
        p = json.loads(s.payload)
    except ValueError:
        return None
    key = conf.get("PUBLIC_KEY", "")
    if not key or not verify(key, p, s.signature) or p.get("install_id") != s.install_id:
        return None
    return p


def status() -> dict:
    s = _state()
    p = _payload(s)
    ev = evaluate(p, timezone.localdate())
    bad = bool(s.payload) and p is None
    mode = "invalid" if bad else ev["mode"]
    required = bool(conf.get("REQUIRED", False))
    return {"activated": bool(s.activation_key), "key_hint": s.activation_key[-4:] if s.activation_key else "", "configured": bool(conf.get("PUBLIC_KEY", "") and conf.get("CONTROL_URL", "")),
            "required": required, "mode": mode, "plan": (p or {}).get("plan", ""), "plan_name": (p or {}).get("plan_name", ""), "shop_name": (p or {}).get("name", ""),
            "features": [] if bad else ev["features"], "valid_until": ev["valid_until"], "grace_until": ev["grace_until"], "days_left": ev["days_left"],
            "last_ok_at": s.last_ok_at.isoformat() if s.last_ok_at else None, "last_try_at": s.last_try_at.isoformat() if s.last_try_at else None, "last_error": s.last_error,
            "unread": Notice.objects.filter(read_at=None, gone=False).count()}


def allowed(feature: str) -> bool:
    """Is this paid feature on? No licence at all: yes, unless the host requires one. A licence: only what its plan lists, while it lasts (and the grace days)."""
    if feature in ALWAYS:
        return True
    cached = cache.get("licence-features")
    if cached is None:
        st = status()
        cached = {"mode": st["mode"], "features": st["features"], "required": st["required"]}
        cache.set("licence-features", cached, 20)
    if cached["mode"] == "none":
        return not cached["required"]
    return feature in cached["features"]


def _forget() -> None:
    cache.delete("licence-features")


def _call(url: str, body: dict) -> dict:
    req = urllib.request.Request(url.rstrip("/") + "/api/console/sync/", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-DSP-Client": "pos"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read())
        except ValueError:
            data = {}
        raise LicenceError(data.get("code", "SERVER"), data.get("message", "The licence server refused."), exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise LicenceError("OFFLINE", "Could not reach the licence server. The last licence keeps working.", 503) from None


def sync(actor=None, key: str = "", ip: str = "") -> dict:
    """Ask the developer's server for the licence and messages. A failure never harms the licence already saved."""
    s = _state()
    url, pub = conf.get("CONTROL_URL", ""), conf.get("PUBLIC_KEY", "")
    if not url or not pub:
        raise LicenceError("NOT_SET_UP", "This installation is not set up to check a licence.", 409)
    use_key = clean_key(key) if key else s.activation_key
    if not use_key:
        raise LicenceError("BAD_KEY", "Type your activation key like DSP-XXXX-XXXX-XXXX.")
    now = timezone.now()
    s.last_try_at = now
    pending = list(Notice.objects.filter(read_at__isnull=False, read_sent=False).values_list("remote_id", flat=True))
    try:
        data = _call(url, {"key": use_key, "install_id": s.install_id, "version": str(conf.get("VERSION", "")), "stats": conf.stats(), "read": pending})
        lic = data.get("licence") or {}
        p, sig = lic.get("payload") or {}, lic.get("signature", "")
        if not verify(pub, p, sig) or p.get("install_id") != s.install_id:
            raise LicenceError("BAD_LICENCE", "The licence from the server could not be trusted.", 502)
        if s.shop_id and p.get("shop_id") != s.shop_id:
            raise LicenceError("OTHER_SHOP", "This key belongs to a different shop than the one activated here.", 409)
    except LicenceError as exc:
        s.last_error = exc.message[:200]
        s.save(update_fields=["last_try_at", "last_error"])
        _forget()
        raise
    s.activation_key, s.shop_id = use_key, p["shop_id"]
    s.payload, s.signature = json.dumps(p, sort_keys=True), sig
    s.last_ok_at, s.last_error = now, ""
    s.save()
    Notice.objects.filter(remote_id__in=pending).update(read_sent=True)
    seen = set()
    for n in data.get("notices") or []:
        seen.add(n["id"])
        created = parse_datetime(n.get("created_at") or "") or now
        Notice.objects.update_or_create(remote_id=n["id"], defaults={"title": str(n.get("title", ""))[:80], "body": str(n.get("body", "")), "kind": str(n.get("kind", "info"))[:12],
                                                                    "created_at": created, "expires_on": n.get("expires_on") or None, "gone": False})
    Notice.objects.exclude(remote_id__in=seen).update(gone=True)       # taken back or expired on the server
    _forget()
    conf.audit("licence.sync", actor=actor, detail={"plan": p.get("plan"), "status": p.get("status")}, ip=ip)
    return status()


def activate(actor, key: str, ip: str = "") -> dict:
    if not clean_key(key):
        raise LicenceError("BAD_KEY", "Type your activation key like DSP-XXXX-XXXX-XXXX.")
    st = sync(actor, key, ip)
    conf.audit("licence.activate", actor=actor, detail={"hint": st["key_hint"]}, ip=ip)
    return st


def tick() -> dict:
    """Called when a person opens the app: syncs when one is due (every few hours), never fails."""
    s = _state()
    if s.activation_key and due_for_sync(s.last_try_at, timezone.now()):
        try:
            sync()
        except LicenceError:
            pass
    return status()


def notice_dict(n: Notice) -> dict:
    return {"id": n.pk, "title": n.title, "body": n.body, "kind": n.kind, "created_at": n.created_at.isoformat(), "read": n.read_at is not None}


def notices() -> list[dict]:
    today = timezone.localdate()
    rows = Notice.objects.filter(gone=False).order_by("-created_at")[:30]
    return [notice_dict(n) for n in rows if not (n.expires_on and n.expires_on < today)]


def mark_read(pk) -> None:
    n = Notice.objects.filter(pk=pk).first()
    if n is None:
        raise LicenceError("NOT_FOUND", "No such message.", 404)
    if n.read_at is None:
        n.read_at = timezone.now()
        n.save(update_fields=["read_at"])
