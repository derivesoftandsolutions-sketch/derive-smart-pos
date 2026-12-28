"""The shop side of the licence. Pure Python (the signature check uses the `cryptography` library).

A licence is a small signed note from the developer's server: which shop, which computer, which plan, which features, valid until when.
The POS trusts it only if the signature checks out against the developer's public key and it names this very computer.
"""
import base64
import json
from datetime import date, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ALWAYS = frozenset({"pos_scan", "pos_image_view"})      # basic billing options every plan has
SYNC_EVERY_HOURS = 6
WARN_DAYS = 14
MODES = ("none", "active", "grace", "expired", "suspended", "unplanned")


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def verify(public_key_b64: str, payload: dict, signature_b64: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64)).verify(base64.b64decode(signature_b64), canonical(payload))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def evaluate(payload: dict | None, today: date) -> dict:
    """What the licence means today: mode, features that work, days left."""
    if not payload:
        return {"mode": "none", "features": [], "days_left": None, "valid_until": None, "grace_until": None}
    try:
        end = date.fromisoformat(payload.get("valid_until") or "")
    except ValueError:
        end = None
    grace = int(payload.get("grace_days") or 0)
    feats = [str(f) for f in payload.get("features", [])]
    if payload.get("status") == "suspended":
        return {"mode": "suspended", "features": [], "days_left": None, "valid_until": end.isoformat() if end else None, "grace_until": None}
    if payload.get("status") != "active" or end is None:
        return {"mode": "unplanned", "features": [], "days_left": None, "valid_until": None, "grace_until": None}
    until = end + timedelta(days=grace)
    base = {"valid_until": end.isoformat(), "grace_until": until.isoformat(), "days_left": (end - today).days}
    if today <= end:
        return {"mode": "active", "features": feats, **base}
    if today <= until:
        return {"mode": "grace", "features": feats, **base}
    return {"mode": "expired", "features": [], **base}


def due_for_sync(last_try, now) -> bool:
    return last_try is None or now - last_try >= timedelta(hours=SYNC_EVERY_HOURS)


KEY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def clean_key(text: str) -> str:
    """What a person typed, as DSP-XXXX-XXXX-XXXX; "" if it cannot be an activation key."""
    t = "".join(ch for ch in str(text or "").upper() if ch.isalnum())
    if t.startswith("DSP"):
        t = t[3:]
    return "DSP-" + "-".join(t[i:i + 4] for i in range(0, 12, 4)) if len(t) == 12 and all(c in KEY_ALPHABET for c in t) else ""
