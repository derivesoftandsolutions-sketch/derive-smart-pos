"""One-time email codes: make, hash, compare. Pure Python (ported from the ssc-auth plug-and-play module)."""
import hashlib
import hmac
import secrets

CODE_LENGTH = 6


def new_code() -> str:
    """A fresh random 6-digit code (leading zeros kept)."""
    return f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"


def looks_like_code(text: str) -> bool:
    return text.isdigit() and len(text) == CODE_LENGTH


def hash_code(secret: str, user_id: str, purpose: str, code: str) -> str:
    """Keyed hash of a code, bound to the person and the purpose. Only this is stored, never the code."""
    return hmac.new(secret.encode(), f"{user_id}:{purpose}:{code}".encode(), hashlib.sha256).hexdigest()


def codes_match(stored_hash: str, secret: str, user_id: str, purpose: str, typed: object) -> bool:
    """True when `typed` made `stored_hash` (constant-time comparison)."""
    text = str(typed or "").strip()
    return looks_like_code(text) and hmac.compare_digest(stored_hash, hash_code(secret, user_id, purpose, text))
