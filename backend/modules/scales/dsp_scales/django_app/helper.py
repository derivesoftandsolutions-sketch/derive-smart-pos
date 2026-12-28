"""The scale helper: a small program on the PC the scale is plugged into. It reads the COM port and sends the raw lines here;
tablets and phones on the Wi-Fi pick them up and understand them in their own browser. Nothing here parses a weight."""
import hashlib
import secrets

from django.db import transaction
from django.utils import timezone

from ..core import KEEP_LINES, clean_lines
from . import conf
from .models import Live, Setting
from .service import ScalesError, get_settings

HASH_KEY = "helper_hash"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def make_token(actor, ip: str = "") -> str:
    """A new helper token. The old one stops working at once. Shown to the manager once; only its hash is kept."""
    if not conf.feature_allowed():
        raise ScalesError("FEATURE_LOCKED", "Weighing scales are not included in your plan.", 403)
    token = secrets.token_urlsafe(24)
    Setting.objects.update_or_create(key=HASH_KEY, defaults={"value": _hash(token)})
    conf.audit("scales.helper_token_made", actor=actor, target_type="scales_settings", target_id="scales", detail={}, ip=ip)
    return token


def has_token() -> bool:
    return Setting.objects.filter(key=HASH_KEY).exists()


def check_token(token: str) -> None:
    row = Setting.objects.filter(key=HASH_KEY).first()
    if not token or row is None or not secrets.compare_digest(row.value, _hash(token)):
        raise ScalesError("BAD_TOKEN", "The helper's token is not right. Make a new one in Store Settings → Scale.", 401)
    if not conf.feature_allowed():
        raise ScalesError("FEATURE_LOCKED", "Weighing scales are not included in your plan.", 403)


def push(token: str, lines, port: str = "") -> int:
    """The helper sends what it just read. Returns how many lines were kept."""
    check_token(token)
    try:
        clean = clean_lines(lines)
    except Exception as exc:  # RuleError
        raise ScalesError(getattr(exc, "code", "BAD_VALUE"), getattr(exc, "message", "Bad lines."), 400) from None
    with transaction.atomic():
        live, _ = Live.objects.select_for_update().get_or_create(pk=1)
        keep = list(live.lines)
        for text in clean:
            live.seq += 1
            keep.append({"seq": live.seq, "text": text})
        live.lines = keep[-KEEP_LINES:]
        live.port = str(port)[:60]
        live.at = timezone.now()
        live.save()
    return len(clean)


def helper_config(token: str) -> dict:
    """What the helper needs to open the port: the same port settings the manager chose in Store Settings."""
    check_token(token)
    s = get_settings()
    return {k: s[k] for k in ("baud", "data_bits", "parity", "stop_bits", "flow", "poll_command", "poll_ms")}


def live(after: int = 0) -> dict:
    """For billing screens: lines newer than `after`, and how long ago the helper last spoke."""
    row = Live.objects.filter(pk=1).first()
    if row is None or row.at is None:
        return {"seq": 0, "lines": [], "age_ms": None, "port": ""}
    age = int((timezone.now() - row.at).total_seconds() * 1000)
    return {"seq": row.seq, "lines": [l for l in row.lines if l["seq"] > after], "age_ms": age, "port": row.port}
