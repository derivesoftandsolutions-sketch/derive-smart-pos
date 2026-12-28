"""Email-code flows: the owner signs up and proves the email, forgot password, reset. Rules live here, views only translate."""
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..core import check_email, check_password, normalize_email
from . import conf, service, verification as ver
from .models import User
from .service import AccountsError

RESETTABLE_ROLES = ("admin", "manager")   # cashier login ids (sam0001@rs.com) are not real inboxes: the admin resets those


def _find(email: str) -> User | None:
    return User.objects.filter(email=normalize_email(email)).first()


def register_owner(email: str, display_name: str, password: str, ip: str = "") -> tuple[User, str]:
    """The first owner signs up: the account exists but stays closed until the emailed code is typed. Returns (user, code)."""
    email = normalize_email(email)
    service._fail_if(check_email(email))
    service._fail_if(check_password(password, email, conf.min_password()))
    hashed = make_password(password)
    try:
        with transaction.atomic():
            if User.objects.filter(is_owner=True, email_verified=True).exists():
                raise AccountsError("SETUP_DONE", "This shop already has an owner. Sign in instead.", 409)
            User.objects.filter(is_owner=True, email_verified=False).delete()    # an earlier try nobody finished: start again
            if User.objects.filter(email=email).exists():
                raise AccountsError("EMAIL_TAKEN", "That email is already used.", 409)
            user = User.objects.create(email=email, display_name=(display_name or email).strip()[:80], role="admin", is_owner=True,
                                       password_hash=hashed, email_verified=False)
            code = ver.issue_code(user, "verify")
    except IntegrityError:
        raise AccountsError("SETUP_DONE", "This shop already has an owner. Sign in instead.", 409)
    conf.audit("setup.owner_registered", actor=user, target=user, ip=ip)
    return user, code


def verify_email(email: str, typed: object, ip: str = "") -> User:
    user = _find(email)
    if user is None:
        raise AccountsError("CODE_EXPIRED", "That code has expired. Ask for a new one.", 400)
    if user.email_verified:
        raise AccountsError("ALREADY_VERIFIED", "This email is already verified. Sign in.", 409)
    ver.check_code(user, "verify", typed)
    User.objects.filter(pk=user.pk).update(email_verified=True)
    user.refresh_from_db()
    conf.audit("auth.email_verified", actor=user, target=user, ip=ip)
    if user.access_requested:
        _tell_owner(user)
        return user
    if conf.send_welcome():
        ver.send_welcome(user.email, user.display_name)
    return user


def resend_verification(email: str) -> str | None:
    """A new code for an account waiting to be verified. None (and no email) for any other email: the answer never tells which."""
    user = _find(email)
    if user is None or user.email_verified:
        return None
    code = ver.issue_code(user, "verify")
    ver.send_verification(user.email, user.display_name, code)
    return code


def forgot_password(email: str) -> str | None:
    """Email a reset code to an owner, admin or manager. None for everyone else (unknown, switched off, cashier, developer)."""
    user = _find(email)
    if user is None or not user.is_active or not user.email_verified or user.role not in RESETTABLE_ROLES or not user.password_hash:
        return None
    code = ver.issue_code(user, "reset")
    ver.send_reset(user.email, user.display_name, code)
    return code


def reset_password(email: str, typed: object, new_password: str, ip: str = "") -> User:
    user = _find(email)
    if user is None or not user.is_active or not user.email_verified or user.role not in RESETTABLE_ROLES:
        raise AccountsError("CODE_EXPIRED", "That code has expired. Ask for a new one.", 400)
    service._fail_if(check_password(new_password, user.email, conf.min_password()))
    ver.check_code(user, "reset", typed)
    User.objects.filter(pk=user.pk).update(password_hash=make_password(new_password), must_change_password=False, failed_attempts=0,
                                           locked_until=None, updated_at=timezone.now())
    service.revoke_sessions(user)      # anyone signed in with the old password is signed out
    conf.audit("user.password_reset", actor=user, target=user, ip=ip)
    return user


# ---- asking for access from the web page ----
REQUEST_ROLES = ("manager", "admin")


def request_access(email: str, display_name: str, password: str, ip: str = "") -> tuple[User | None, str | None]:
    """A new person signs up. The account stays closed (inactive, no real role) until they prove the email AND the owner approves.
    Returns (user, code); (None, None) when the email already belongs to someone: the page gives the same answer either way."""
    email = normalize_email(email)
    service._fail_if(check_email(email))
    service._fail_if(check_password(password, email, conf.min_password()))
    if not User.objects.filter(is_owner=True, email_verified=True).exists():
        raise AccountsError("NO_OWNER", "This shop has no owner yet. Create the owner account first.", 409)
    hashed = make_password(password)
    existing = _find(email)
    if existing is not None:
        if not (existing.access_requested and not existing.email_verified):
            return None, None       # a real account, a switched-off one or an earlier decision: say nothing about it
        User.objects.filter(pk=existing.pk).update(display_name=(display_name or email).strip()[:80], password_hash=hashed)
        user = User.objects.get(pk=existing.pk)
    else:
        try:
            with transaction.atomic():
                user = User.objects.create(email=email, display_name=(display_name or email).strip()[:80], role="manager", is_active=False,
                                           access_requested=True, email_verified=False, password_hash=hashed)
        except IntegrityError:
            return None, None
    code = ver.issue_code(user, "verify")
    conf.audit("access.requested", actor=user, target=user, ip=ip)
    return user, code


def _tell_owner(user: User) -> None:
    """Best effort: the owner gets an email, and the request also shows on Manage People."""
    owner = User.objects.filter(is_owner=True, is_active=True, email_verified=True).first()
    if owner:
        ver.send("access", owner.email, f"{user.display_name} asked for access", [f"Hi {owner.display_name},",
                 f"{user.display_name} ({user.email}) verified their email and asked for access. Open Manage People to approve or decline."])


def pending_requests() -> list[User]:
    return list(User.objects.filter(access_requested=True, email_verified=True).order_by("created_at"))


def decide_request(actor: User, user_id, approve: bool, role: str = "manager", ip: str = "") -> User:
    user = User.objects.filter(pk=user_id, access_requested=True, email_verified=True).first()
    if user is None:
        raise AccountsError("NOT_FOUND", "That request is not waiting any more.", 404)
    if approve:
        if role not in REQUEST_ROLES:
            raise AccountsError("INVALID", "Choose manager or admin.", 400)
        service._check_limit(role)
        User.objects.filter(pk=user.pk).update(role=role, is_active=True, access_requested=False, must_change_password=False, updated_at=timezone.now())
        conf.audit("access.approved", actor=actor, target=user, detail={"role": role}, ip=ip)
        ver.send("access", user.email, f"Your {conf.brand()} access is approved", [f"Hi {user.display_name},", f"The shop owner approved your access as {role}. You can sign in now."])
    else:
        User.objects.filter(pk=user.pk).update(access_requested=False, is_active=False, updated_at=timezone.now())
        conf.audit("access.declined", actor=actor, target=user, ip=ip)
    user.refresh_from_db()
    return user
