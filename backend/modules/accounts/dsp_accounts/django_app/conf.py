"""Reads the host's ACCOUNTS_* settings. The module imports nothing from the host."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

from ..core import build_role_permissions

log = logging.getLogger("dsp_accounts")


def get(name: str, default=None):
    return getattr(settings, f"ACCOUNTS_{name}", default)


def enforce() -> bool:
    return bool(get("ENFORCE", True))


def developer_mode() -> bool:
    """Off in a shop. On only while developing or testing: it adds the developer sign-in."""
    return bool(get("DEVELOPER_MODE", False))


def api_prefix() -> str:
    return get("API_PREFIX", "/api/")


def routes() -> list:
    return list(get("ROUTES", []))


def role_table():
    return build_role_permissions(get("ROLE_PERMISSIONS", {}))


def max_failed() -> int:
    return int(get("MAX_FAILED", 5))


def lock_minutes() -> int:
    return int(get("LOCK_MINUTES", 5))


def session_hours() -> float:
    return float(get("SESSION_HOURS", 12))


def idle_minutes() -> int:
    return int(get("IDLE_MINUTES", 0))  # 0 = no idle timeout


def min_password() -> int:
    return int(get("MIN_PASSWORD", 8))


def pin_range() -> tuple[int, int]:
    return int(get("PIN_MIN", 4)), int(get("PIN_MAX", 8))


def cookie_name() -> str:
    return get("COOKIE_NAME", "dsp_session")


def cookie_secure() -> bool:
    return bool(get("COOKIE_SECURE", False))


def client_header_meta() -> str:
    """The request header that proves the call came from our own page (Django META name)."""
    return "HTTP_" + str(get("CLIENT_HEADER", "X-DSP-Client")).upper().replace("-", "_")


def role_limits() -> dict:
    """{"cashier": 2}: most ACTIVE accounts per role. The host's provider can read it from the licence."""
    path = get("LIMITS_PROVIDER", "")
    if not path:
        return {}
    try:
        return dict(import_string(path)() or {})
    except Exception:
        log.exception("accounts limits provider failed; no limit applied")
        return {}


def login_domain() -> str:
    """The part after @ in a cashier's login id (rs.com). The host's ACCOUNTS_LOGIN_DOMAIN provider reads it from the shop's details."""
    from ..core import clean_domain
    path = get("LOGIN_DOMAIN", "")
    if path:
        try:
            if domain := clean_domain(str(import_string(path)() or "")):
                return domain
        except Exception:
            log.exception("accounts login domain provider failed")
    return "shop.com"


def login_gate():
    """An optional check run on every sign-in, after the password is right and before the session starts: gate(request, user) -> message to refuse, or None."""
    path = get("LOGIN_GATE", "")
    return import_string(path) if path else None


def audit(action: str, *, actor=None, target=None, detail=None, ip: str = "") -> None:
    """Best effort: a broken audit log must never lock the shop out of signing in."""
    path = get("AUDIT_SINK", "")
    if not path:
        return
    try:
        import_string(path)(
            action,
            actor_id=str(actor.id) if actor else "", actor_name=actor.email if actor else "",
            target_type="user" if target else "", target_id=str(target.id) if target else "",
            detail=detail or {}, ip=ip,
        )
    except Exception:
        log.exception("could not write audit entry %s", action)


# ---- email codes (sign-up verification, forgot password) ----
def verify_owner_email() -> bool:
    """True: the owner proves the email with a code before the account works. False (module default): created and signed in at once."""
    return bool(get("VERIFY_OWNER_EMAIL", False))


def code_minutes() -> int:
    return int(get("CODE_MINUTES", 10))


def code_max_attempts() -> int:
    return int(get("CODE_MAX_ATTEMPTS", 5))


def resend_seconds() -> int:
    return int(get("RESEND_SECONDS", 60))


def max_sends_per_hour() -> int:
    return int(get("MAX_SENDS_PER_HOUR", 5))


def send_welcome() -> bool:
    return bool(get("SEND_WELCOME", True))


def proxy_hops() -> int:
    return max(0, int(get("PROXY_HOPS", 0)))


def email_accent() -> str:
    value = str(get("EMAIL_ACCENT", "#f5d54a"))
    return value if value.startswith("#") and len(value) in (4, 7) and value[1:].isalnum() else "#f5d54a"   # goes into an HTML style attribute


def brand() -> str:
    """The name shown in emails: the host's ACCOUNTS_BRAND provider (the shop name), else a fixed text."""
    path = get("BRAND", "")
    if path:
        try:
            if name := str(import_string(path)() or "").strip():
                return name[:60]
        except Exception:
            log.exception("accounts brand provider failed")
    return "Derive POS"


def show_dev_code() -> bool:
    """While testing with the console email backend there is no inbox, so the reply may carry the code. Never in production."""
    value = get("SHOW_DEV_CODE", None)
    if value is None:
        return bool(settings.DEBUG and "console" in str(getattr(settings, "EMAIL_BACKEND", "")))
    return bool(value)
