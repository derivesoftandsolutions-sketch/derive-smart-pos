"""Email codes: make one, check one, send the emails, limit the callers. Ported from the ssc-auth plug-and-play module.
A code is never stored or logged in clear (only a keyed hash), is used once, and burns after too many wrong tries."""
import html
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from ..core import codes_match, hash_code, new_code
from . import conf
from .models import EmailCode, EmailLog, User
from .service import AccountsError


class CodeError(AccountsError):
    """A refusal about a code; the views answer it like any other accounts error."""


def client_ip(request) -> str:
    """The caller's address. With ACCOUNTS_PROXY_HOPS = n, the address the n-th proxy from the right saw."""
    hops = conf.proxy_hops()
    if hops:
        parts = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops]
    return request.META.get("REMOTE_ADDR", "unknown")


def throttle(request, bucket: str, limit: int = 20, seconds: int = 3600) -> None:
    """Count one call from this address; CodeError RATE_LIMIT when it is over `limit` within `seconds`."""
    key = f"accounts-code:{bucket}:{client_ip(request)}"
    count = cache.get(key, 0) + 1
    cache.set(key, count, seconds)
    if count > limit:
        raise CodeError("RATE_LIMIT", "Too many attempts from this device. Try again later.", 429)


def issue_code(user: User, purpose: str) -> str:
    """A fresh 6-digit code that retires older ones. CodeError when asked too often."""
    now = timezone.now()
    recent = EmailCode.objects.filter(user=user, purpose=purpose, created_at__gte=now - timedelta(hours=1))
    last = recent.order_by("-created_at").first()
    if last and (now - last.created_at).total_seconds() < conf.resend_seconds():
        wait = conf.resend_seconds() - int((now - last.created_at).total_seconds())
        raise CodeError("TOO_SOON", f"Please wait {wait} seconds before asking for another code.", 429)
    if recent.count() >= conf.max_sends_per_hour():
        raise CodeError("TOO_MANY", "Too many codes requested. Try again in an hour.", 429)
    EmailCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=now)
    code = new_code()
    EmailCode.objects.create(user=user, purpose=purpose, code_hash=hash_code(settings.SECRET_KEY, str(user.pk), purpose, code),
                             expires_at=now + timedelta(minutes=conf.code_minutes()))
    return code


def check_code(user: User, purpose: str, typed: object) -> None:
    """Use the code up if it is right. Wrong guesses are counted; too many burn the code."""
    now = timezone.now()
    row = EmailCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True).order_by("-created_at").first()
    if row is None or row.expires_at < now:
        raise CodeError("CODE_EXPIRED", "That code has expired. Ask for a new one.")
    if row.attempts >= conf.code_max_attempts():
        raise CodeError("CODE_LOCKED", "Too many wrong tries. Ask for a new code.", 429)
    if not codes_match(row.code_hash, settings.SECRET_KEY, str(user.pk), purpose, typed):
        row.attempts += 1
        if row.attempts >= conf.code_max_attempts():
            row.used_at = now
        row.save(update_fields=["attempts", "used_at"])
        left = max(0, conf.code_max_attempts() - row.attempts)
        raise CodeError("CODE_WRONG", f"That code is not right. {left} tries left." if left else "Too many wrong tries. Ask for a new code.")
    row.used_at = now
    row.save(update_fields=["used_at"])


# ---------------------------------------------------------------- the emails
def _wrap(title: str, lines: list[str], big: str = "") -> str:
    accent = conf.email_accent()
    body = "".join(f"<p style='margin:0 0 12px'>{html.escape(line)}</p>" for line in lines)
    code = (f"<p style='margin:16px 0;font-size:30px;letter-spacing:8px;font-weight:700;color:#1f1f1f;background:{accent};"
            f"display:inline-block;padding:10px 18px;border-radius:10px'>{html.escape(big)}</p>") if big else ""
    return ("<div style='font-family:Arial,sans-serif;max-width:480px;margin:auto;padding:24px;color:#222'>"
            f"<h2 style='margin:0 0 16px;border-bottom:3px solid {accent};padding-bottom:8px'>{html.escape(title)}</h2>"
            f"{body}{code}<p style='margin-top:24px;font-size:12px;color:#777'>{html.escape(conf.brand())}</p></div>")


def send(kind: str, to: str, subject: str, lines: list[str], big: str = "") -> bool:
    """Send one email. False (and a log row saying why, without the body) when delivery fails: a mail problem never breaks the person's action."""
    text = "\n\n".join(lines + ([big] if big else []) + [conf.brand()])
    logged = (subject.replace(big, "******") if big else subject)[:200]    # the subject carries the code; the log must not keep a live one
    try:
        message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to])
        message.attach_alternative(_wrap(subject, lines, big), "text/html")
        message.send(fail_silently=False)
    except Exception as err:  # noqa: BLE001
        EmailLog.objects.create(to=to, kind=kind, subject=logged, ok=False, error=type(err).__name__)
        return False
    EmailLog.objects.create(to=to, kind=kind, subject=logged, ok=True)
    return True


def send_verification(to: str, name: str, code: str) -> bool:
    return send("verify", to, f"{code} is your {conf.brand()} verification code",
                [f"Hi {name or 'there'},", f"Use this code to verify your email. It works for {conf.code_minutes()} minutes.",
                 "If you did not create an account, ignore this email."], code)


def send_reset(to: str, name: str, code: str) -> bool:
    return send("reset", to, f"{code} is your {conf.brand()} password reset code",
                [f"Hi {name or 'there'},", f"Use this code to choose a new password. It works for {conf.code_minutes()} minutes.",
                 "If you did not ask for this, ignore this email; your password is unchanged."], code)


def send_welcome(to: str, name: str) -> bool:
    return send("welcome", to, f"Welcome to {conf.brand()}",
                [f"Hi {name or 'there'},", "Your email is verified and your account is ready. You can sign in now."])
