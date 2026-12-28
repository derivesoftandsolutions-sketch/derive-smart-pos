"""Meeting rules. Pure Python: no Django, no network.

A join code is one person's key to one meeting. It is made of a short public reference (to find the invitation) and a
signature only the server can make (HMAC of the reference, the meeting and the person). The code is not stored: the server
works it out again when it is needed, so there is nothing in the database to steal. It also opens the door only for the
person it was made for.
"""
import hashlib
import hmac
import re

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # no 0 O 1 I
REF_LEN = 4
SIG_LEN = 8
MAX_PEOPLE = 8            # everyone connects to everyone, so a small room stays smooth
PRESENT_SECONDS = 20      # someone who has not been heard from for this long is shown as away
MAX_SIGNAL = 24000        # bytes of one offer / answer / candidate
MAX_CHAT = 1000
SIGNAL_KINDS = ("offer", "answer", "ice", "bye")
MAX_TRIES = 6             # wrong codes allowed in WINDOW seconds
WINDOW = 600
HOURS_OPEN = 12           # a meeting nobody ended closes by itself


def _digest(secret: str, ref: str, meeting_id: str, user_id: str) -> str:
    raw = hmac.new(secret.encode(), f"{ref}|{meeting_id}|{user_id}".encode(), hashlib.sha256).digest()
    n = int.from_bytes(raw[:8], "big")
    out = []
    for _ in range(SIG_LEN):
        n, r = divmod(n, len(ALPHABET))
        out.append(ALPHABET[r])
    return "".join(out)


def make_code(secret: str, ref: str, meeting_id: str, user_id: str) -> str:
    """The code as it is shown: three groups of four, like K7M2-9QXA-3BTD."""
    raw = ref + _digest(secret, ref, meeting_id, user_id)
    return "-".join(raw[i:i + 4] for i in range(0, len(raw), 4))


def clean_code(text: str) -> str:
    """What a person typed, made into the plain 12 letters (spaces, dashes and case do not matter); "" if it cannot be a code."""
    t = re.sub(r"[\s\-]", "", str(text or "")).upper()
    return t if len(t) == REF_LEN + SIG_LEN and all(c in ALPHABET for c in t) else ""


def split_code(text: str) -> tuple[str, str]:
    t = clean_code(text)
    return (t[:REF_LEN], t[REF_LEN:]) if t else ("", "")


def check_code(secret: str, text: str, meeting_id: str, user_id: str) -> bool:
    ref, sig = split_code(text)
    return bool(ref) and hmac.compare_digest(sig, _digest(secret, ref, meeting_id, user_id))


def new_ref(rand) -> str:
    """A reference for a new invitation; `rand` is a function that picks one of a list (random.choice or secrets.choice)."""
    return "".join(rand(ALPHABET) for _ in range(REF_LEN))


def clean_text(text: str, limit: int = MAX_CHAT) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text or "")).strip()[:limit]


def clean_title(text: str) -> str:
    return clean_text(text, 80)
