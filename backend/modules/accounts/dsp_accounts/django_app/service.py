"""Accounts logic: owner setup, sign-in, sessions, user management. Every rule lives here, not in the views."""
import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password as _check_hash
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.db.models import F, Max
from django.utils import timezone

from ..core import (MAX_CASHIER_NO, ROLES, TEMP_ALPHABET, check_password, check_pin, check_email, first_name_of, login_id,
                    normalize_email)
from . import conf
from .models import Session, User

_DUMMY_HASH = None


class AccountsError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _fail_if(message: str | None, code: str = "INVALID") -> None:
    if message:
        raise AccountsError(code, message, 400)


def _burn_time() -> None:
    """Hash something so an unknown email takes as long as a wrong password."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = make_password("not-a-real-password")
    _check_hash("wrong", _DUMMY_HASH)


# ---------------------------------------------------------------- setup
def needs_setup() -> bool:
    """True until an owner exists whose email is verified (an owner who only signed up and has not typed the code does not count)."""
    return not User.objects.filter(is_owner=True, email_verified=True).exists()


def create_owner(email: str, display_name: str, password: str, ip: str = "") -> User:
    email = normalize_email(email)
    _fail_if(check_email(email))
    _fail_if(check_password(password, email, conf.min_password()))
    hashed = make_password(password)
    try:
        with transaction.atomic():
            if User.objects.filter(is_owner=True).exists():  # a developer account does not count: the shop still needs its owner
                raise AccountsError("SETUP_DONE", "This shop already has an owner. Sign in instead.", 409)
            user = User.objects.create(email=email, display_name=(display_name or email).strip()[:80],
                                       role="admin", is_owner=True, password_hash=hashed)
    except IntegrityError:
        raise AccountsError("SETUP_DONE", "This shop already has an owner. Sign in instead.", 409)
    conf.audit("setup.owner_created", actor=user, target=user, ip=ip)
    return user


# ---------------------------------------------------------------- sessions
def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def start_session(user: User, ip: str = "", user_agent: str = "") -> tuple[str, Session]:
    raw = secrets.token_urlsafe(32)
    now = timezone.now()
    session = Session.objects.create(
        user=user, token_hash=_hash_token(raw), created_at=now, last_seen_at=now,
        expires_at=now + timedelta(hours=conf.session_hours()), ip=ip[:64], user_agent=user_agent[:200])
    return raw, session


def authenticate_token(raw: str):
    """Return (user, session) for a live token, else None."""
    if not raw or len(raw) > 200:
        return None
    session = Session.objects.select_related("user").filter(token_hash=_hash_token(raw)).first()
    if session is None:
        return None
    now = timezone.now()
    idle = conf.idle_minutes()
    if session.expires_at <= now or (idle and session.last_seen_at + timedelta(minutes=idle) <= now) \
            or not session.user.is_active:
        session.delete()
        return None
    if now - session.last_seen_at > timedelta(seconds=60):
        Session.objects.filter(pk=session.pk).update(last_seen_at=now)
    return session.user, session


def revoke_sessions(user: User, keep: Session | None = None) -> None:
    qs = Session.objects.filter(user=user)
    if keep is not None:
        qs = qs.exclude(pk=keep.pk)
    qs.delete()


def logout(user: User, session: Session, ip: str = "") -> None:
    session.delete()
    conf.audit("auth.logout", actor=user, ip=ip)


# ---------------------------------------------------------------- sign in
def _register_failure(user: User, now, ip: str) -> None:
    """One more wrong secret for this account; enough of them lock it (same rule for sign-in and for checks inside a session)."""
    User.objects.filter(pk=user.pk).update(failed_attempts=F("failed_attempts") + 1)
    user.refresh_from_db()
    if user.failed_attempts >= conf.max_failed():
        User.objects.filter(pk=user.pk).update(failed_attempts=0, locked_until=now + timedelta(minutes=conf.lock_minutes()))
        conf.audit("auth.locked", actor=user, detail={"minutes": conf.lock_minutes()}, ip=ip)


def login(email: str, secret: str, mode: str = "password", ip: str = "", user_agent: str = "", as_: str = "user", gate=None):
    """mode "password" (everyone) or "pin" (cashiers only). `as_` is "user" (shop people) or "developer" (only when developer
    mode is on). The two doors never open for the other kind of account. Returns (user, raw_token)."""
    email = normalize_email(email)
    wrong = AccountsError("INVALID_CREDENTIALS", "Wrong email or " + ("PIN." if mode == "pin" else "password."), 401)
    user = User.objects.filter(email=email).first()
    now = timezone.now()
    if user is None or (not user.is_active and not user.access_requested) or not isinstance(secret, str) or not secret:
        _burn_time()
        # the typed name is not logged: people sometimes type their password into the email box
        conf.audit("auth.login_failed", actor=user, detail={"mode": mode, "reason": (
            "unknown or disabled" if user is None or not user.is_active else "empty")}, ip=ip)
        raise wrong
    if user.locked_until and user.locked_until > now:
        minutes = int((user.locked_until - now).total_seconds() // 60) + 1
        conf.audit("auth.login_refused_locked", actor=user, ip=ip)
        raise AccountsError("LOCKED", f"Too many wrong attempts. Try again in {minutes} minute(s), or ask the admin to unlock.", 423)

    door_ok = (conf.developer_mode() and user.role == "developer") if as_ == "developer" else user.role != "developer"
    if mode == "pin":
        ok = door_ok and user.role == "cashier" and bool(user.pin_hash) and _check_hash(secret, user.pin_hash)
    else:
        ok = door_ok and bool(user.password_hash) and _check_hash(secret, user.password_hash)
    if not ok:
        _register_failure(user, now, ip)
        conf.audit("auth.login_failed", actor=user, detail={"mode": mode}, ip=ip)
        raise wrong

    if not user.email_verified:   # only said after the right password, so a stranger cannot learn which emails are waiting
        raise AccountsError("EMAIL_NOT_VERIFIED", "Verify your email first. Enter the code we sent you.", 403)
    if not user.is_active:        # only a signed-up person waiting for approval gets this far (see the first check)
        raise AccountsError("ACCESS_PENDING", "Your request is waiting for the shop owner to approve it. You can sign in after that.", 403)
    if gate is not None and (refusal := gate(user)):
        conf.audit("auth.login_refused_device", actor=user, detail={"reason": refusal[:100]}, ip=ip)
        raise AccountsError("DEVICE_NOT_ALLOWED", refusal, 403)
    User.objects.filter(pk=user.pk).update(failed_attempts=0, locked_until=None, last_login_at=now)
    user.refresh_from_db()
    raw, _ = start_session(user, ip, user_agent)
    conf.audit("auth.login", actor=user, detail={"mode": mode, "as": as_}, ip=ip)
    return user, raw


def create_developer(email: str, display_name: str, password: str, ip: str = "") -> User:
    """Used by the create_developer command. Refused unless developer mode is on. Never reachable from the web."""
    if not conf.developer_mode():
        raise AccountsError("DEVELOPER_OFF", "Developer mode is switched off (set DSP_DEVELOPER_MODE=1).", 403)
    email = normalize_email(email)
    _fail_if(check_email(email))
    _fail_if(check_password(password, email, conf.min_password()))
    try:
        with transaction.atomic():
            user = User.objects.create(email=email, display_name=(display_name or "Developer").strip()[:80], role="developer",
                                       password_hash=make_password(password))
    except IntegrityError:
        raise AccountsError("EMAIL_TAKEN", "That email is already in use.", 409) from None
    conf.audit("developer.created", actor=user, target=user, ip=ip)
    return user


def quick_login(ip: str = "", user_agent: str = ""):
    """Development only: the developer signs in with one click, no email or password. Refused unless developer mode is on, so a shop
    never has this door. Nobody else has a one-click door: owners, managers and cashiers always use an email and a password.
    Returns (user, raw_token)."""
    if not conf.developer_mode():
        raise AccountsError("DEVELOPER_OFF", "One-click sign-in is only for development (developer mode is off).", 403)
    user = User.objects.filter(email="developer@dev.test").first()
    if user is None:
        user = User.objects.create(email="developer@dev.test", display_name="Developer", role="developer", password_hash=make_password(secrets.token_urlsafe(24)))
        conf.audit("developer.account_created", actor=user, target=user, ip=ip)
    elif not user.is_active:
        raise AccountsError("INVALID_CREDENTIALS", "That developer account is switched off.", 401)
    User.objects.filter(pk=user.pk).update(failed_attempts=0, locked_until=None, last_login_at=timezone.now())
    user.refresh_from_db()
    raw, _ = start_session(user, ip, user_agent)
    conf.audit("auth.login", actor=user, detail={"mode": "quick", "as": "developer"}, ip=ip)
    return user, raw


# ---------------------------------------------------------------- own password
def change_password(user: User, session: Session, current: str, new: str, ip: str = "") -> None:
    if not isinstance(current, str) or not user.password_hash or not _check_hash(current, user.password_hash):
        conf.audit("auth.password_change_failed", actor=user, ip=ip)
        raise AccountsError("INVALID_CREDENTIALS", "The current password is wrong.", 401)
    _fail_if(check_password(new, user.email, conf.min_password()))
    if new == current:
        raise AccountsError("INVALID", "Choose a password you have not used just now.", 400)
    User.objects.filter(pk=user.pk).update(password_hash=make_password(new), must_change_password=False)
    revoke_sessions(user, keep=session)
    conf.audit("user.password_changed", actor=user, target=user, ip=ip)


def change_own_email(user: User, password: str, new_email: str, ip: str = "") -> User:
    """The signed-in person changes their own sign-in email. Needs the current password (a stolen open session is not enough);
    wrong passwords count towards the same lock as at sign-in. Sessions stay."""
    now = timezone.now()
    user.refresh_from_db()
    if user.locked_until and user.locked_until > now:
        raise AccountsError("LOCKED", "Too many wrong attempts. Try again in a few minutes, or ask the admin to unlock.", 423)
    if not user.password_hash:
        raise AccountsError("NO_PASSWORD", "This account signs in with a PIN only. Ask the admin to change the email.", 400)
    if not isinstance(password, str) or not _check_hash(password, user.password_hash):
        _register_failure(user, now, ip)
        conf.audit("auth.email_change_failed", actor=user, ip=ip)
        raise AccountsError("INVALID_CREDENTIALS", "The password is wrong.", 401)
    User.objects.filter(pk=user.pk).update(failed_attempts=0)  # the right password was typed: earlier slips are forgiven
    return _set_email(user, user, new_email, ip)


def _set_email(actor: User, user: User, new_email: str, ip: str) -> User:
    new_email = normalize_email(new_email)
    _fail_if(check_email(new_email))
    if new_email == user.email:
        raise AccountsError("INVALID", "That is already the email.", 400)
    old = user.email
    try:
        with transaction.atomic():
            User.objects.filter(pk=user.pk).update(email=new_email)
    except IntegrityError:
        raise AccountsError("EMAIL_TAKEN", "That email is already used.", 409)
    user.refresh_from_db()
    conf.audit("user.email_changed", actor=actor, target=user, detail={"old": old, "new": new_email}, ip=ip)
    return user


# ---------------------------------------------------------------- user management (admin)
def _active_count(role: str, exclude: User | None = None) -> int:
    qs = User.objects.filter(role=role, is_active=True)
    return qs.exclude(pk=exclude.pk).count() if exclude else qs.count()


def _check_limit(role: str, exclude: User | None = None) -> None:
    limit = conf.role_limits().get(role)
    if limit is not None and _active_count(role, exclude) >= int(limit):
        raise AccountsError("PLAN_LIMIT", f"Your plan allows {int(limit)} active {role} account(s). "
                                          "Disable one first, or upgrade the plan.", 402)


def _other_active_admin_exists(excluding: User) -> bool:
    return User.objects.filter(role="admin", is_active=True).exclude(pk=excluding.pk).exists()


def _credentials(role: str, password: str, pin: str, required: bool):
    low, high = conf.pin_range()
    if pin:
        if role != "cashier":
            raise AccountsError("INVALID", "Only cashiers sign in with a PIN.", 400)
        _fail_if(check_pin(pin, low, high))
    if role != "cashier" and required and not password:
        raise AccountsError("INVALID", "A password is required.", 400)
    if role == "cashier" and required and not (password or pin):
        raise AccountsError("INVALID", "Give the cashier a PIN or a password.", 400)


def create_user(actor: User, *, email: str, display_name: str, role: str, password: str = "", pin: str = "",
                can_cancel_bill: bool = False, ip: str = "") -> User:
    email = normalize_email(email)
    _fail_if(check_email(email))
    if role not in ROLES:
        raise AccountsError("INVALID", "Unknown role.", 400)
    _credentials(role, password, pin, required=True)
    if password:
        _fail_if(check_password(password, email, conf.min_password()))
    _check_limit(role)
    try:
        with transaction.atomic():  # a savepoint: a taken email must not spoil a surrounding transaction
            user = User.objects.create(
                email=email, display_name=(display_name or email).strip()[:80], role=role,
                password_hash=make_password(password) if password else "", pin_hash=make_password(pin) if pin else "",
                can_cancel_bill=bool(can_cancel_bill) and role == "cashier", must_change_password=bool(password))
    except IntegrityError:
        raise AccountsError("EMAIL_TAKEN", "That email is already used.", 409)
    conf.audit("user.created", actor=actor, target=user, detail={"email": email, "role": role,
                                                                "can_cancel_bill": user.can_cancel_bill}, ip=ip)
    return user


def next_cashier_no() -> int:
    """The next number: one more than the highest ever given, so a number is never reused even when a cashier is switched off."""
    return (User.objects.aggregate(m=Max("cashier_no"))["m"] or 0) + 1


def cashier_preview(name: str) -> dict:
    no = next_cashier_no()
    return {"domain": conf.login_domain(), "number": no, "login_id": login_id(name, no, conf.login_domain()) if first_name_of(name) else ""}


def temp_password() -> str:
    """A one-time password the admin hands over. The cashier must change it at the first sign-in."""
    while True:
        text = "".join(secrets.choice(TEMP_ALPHABET) for _ in range(10))
        if not check_password(text):
            return text


def create_cashier(actor: User, *, name: str, can_cancel_bill: bool = False, ip: str = "") -> tuple[User, str]:
    """Make a cashier with the next login id (sam0001@rs.com) and a one-time password. Returns (user, password)."""
    name = (name or "").strip()
    if not first_name_of(name):
        raise AccountsError("INVALID", "Type the cashier's first name (letters and numbers).", 400)
    _check_limit("cashier")
    password = temp_password()
    for _ in range(5):  # two admins pressing Add at once can pick the same number: the loser tries the next
        no = next_cashier_no()
        if no > MAX_CASHIER_NO:
            raise AccountsError("INVALID", "All cashier numbers up to 9999 are used.", 400)
        email = login_id(name, no, conf.login_domain())
        try:
            with transaction.atomic():
                user = User.objects.create(email=email, display_name=name[:80], role="cashier", cashier_no=no,
                                           password_hash=make_password(password), must_change_password=True,
                                           can_cancel_bill=bool(can_cancel_bill))
            break
        except IntegrityError:
            continue
    else:
        raise AccountsError("EMAIL_TAKEN", "Could not make a free login id. Try again.", 409)
    conf.audit("user.created", actor=actor, target=user, detail={"email": email, "role": "cashier", "can_cancel_bill": user.can_cancel_bill, "cashier_no": no}, ip=ip)
    return user, password


def update_user(actor: User, user: User, *, display_name=None, role=None, is_active=None, can_cancel_bill=None,
                email=None, ip: str = "") -> User:
    changes: dict[str, list] = {}
    is_self = actor.pk == user.pk
    if email is not None and normalize_email(email) != user.email:
        if is_self:
            raise AccountsError("FORBIDDEN_CHANGE", "Change your own email on the Account screen (it asks for your password).", 400)
        if user.is_owner:
            raise AccountsError("FORBIDDEN_CHANGE", "Only the owner can change the owner's email.", 400)
        new_email = normalize_email(email)
        _fail_if(check_email(new_email))
        changes["email"] = [user.email, new_email]
        user.email = new_email
    if role is not None and role != user.role:
        if role not in ROLES:
            raise AccountsError("INVALID", "Unknown role.", 400)
        if is_self or user.is_owner:
            raise AccountsError("FORBIDDEN_CHANGE", "The owner's role and your own role cannot be changed.", 400)
        if role != "cashier" and not user.password_hash:
            raise AccountsError("INVALID", "Set a password for this person first (reset password), then change the role.", 400)
        if user.role == "admin" and not _other_active_admin_exists(user):
            raise AccountsError("LAST_ADMIN", "There must always be one active admin.", 400)
        if user.is_active:
            _check_limit(role, exclude=user)
        changes["role"] = [user.role, role]
        user.role = role
        if role != "cashier":
            user.pin_hash = ""
            if user.can_cancel_bill:
                changes["can_cancel_bill"] = [True, False]
                user.can_cancel_bill = False
    if is_active is not None and bool(is_active) != user.is_active:
        if not is_active and (is_self or user.is_owner):
            raise AccountsError("FORBIDDEN_CHANGE", "The owner and your own account cannot be disabled.", 400)
        if not is_active and user.role == "admin" and not _other_active_admin_exists(user):
            raise AccountsError("LAST_ADMIN", "There must always be one active admin.", 400)
        if is_active:
            _check_limit(user.role, exclude=user)
        changes["is_active"] = [user.is_active, bool(is_active)]
        user.is_active = bool(is_active)
    if can_cancel_bill is not None and bool(can_cancel_bill) != user.can_cancel_bill:
        if user.role != "cashier":
            raise AccountsError("INVALID", "The cancel-bill switch is only for cashiers.", 400)
        changes["can_cancel_bill"] = [user.can_cancel_bill, bool(can_cancel_bill)]
        user.can_cancel_bill = bool(can_cancel_bill)
    if display_name is not None and display_name.strip() and display_name.strip()[:80] != user.display_name:
        changes["display_name"] = [user.display_name, display_name.strip()[:80]]
        user.display_name = display_name.strip()[:80]
    if not changes:
        return user
    try:
        with transaction.atomic():
            user.save()
    except IntegrityError:
        raise AccountsError("EMAIL_TAKEN", "That email is already used.", 409)
    rest = {k: v for k, v in changes.items() if k != "email"}
    if rest.keys() & {"role", "is_active", "can_cancel_bill"}:
        revoke_sessions(user)  # rights changed: the person signs in again and gets the new ones
    if "email" in changes:
        conf.audit("user.email_changed", actor=actor, target=user, detail={"old": changes["email"][0], "new": changes["email"][1]}, ip=ip)
    if rest:
        action = "user.permission_changed" if ("role" in rest or "can_cancel_bill" in rest) else "user.updated"
        if "is_active" in rest:
            conf.audit("user.disabled" if not user.is_active else "user.enabled", actor=actor, target=user, ip=ip)
        conf.audit(action, actor=actor, target=user, detail={"changes": rest}, ip=ip)
    return user


def reset_credentials(actor: User, user: User, *, password: str = "", pin: str = "", ip: str = "") -> User:
    """A new password or PIN typed by the admin. See new_password() for one made by the system."""
    if not password and not pin:
        raise AccountsError("INVALID", "Give a new password or a new PIN.", 400)
    _credentials(user.role, password, pin, required=False)
    if password:
        _fail_if(check_password(password, user.email, conf.min_password()))
        user.password_hash = make_password(password)
        user.must_change_password = True  # a password someone else typed is changed at the next sign-in
    if pin:
        user.pin_hash = make_password(pin)
    user.failed_attempts, user.locked_until = 0, None
    user.save()
    revoke_sessions(user)
    conf.audit("user.credentials_reset", actor=actor, target=user, detail={"changed": [n for n, v in (("password", password), ("pin", pin)) if v]}, ip=ip)
    return user


def unlock_user(actor: User, user: User, ip: str = "") -> User:
    user.failed_attempts, user.locked_until = 0, None
    user.save()
    conf.audit("user.unlocked", actor=actor, target=user, ip=ip)
    return user


def user_dict(user: User) -> dict:
    perms = user.permissions()
    locked = bool(user.locked_until and user.locked_until > timezone.now())
    return {
        "id": str(user.id), "email": user.email, "display_name": user.display_name, "role": user.role,
        "is_active": user.is_active, "access_requested": user.access_requested, "is_owner": user.is_owner, "cashier_no": user.cashier_no, "can_cancel_bill": user.can_cancel_bill,
        "has_pin": bool(user.pin_hash), "has_password": bool(user.password_hash), "must_change_password": user.must_change_password, "locked": locked,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat(),
        "permissions": ["*"] if "*" in perms else sorted(perms),
    }


def new_password(actor: User, user: User, ip: str = "") -> tuple[User, str]:
    """Reset a person's password to a fresh one-time password the admin can read out or share."""
    if user.is_owner and actor.pk != user.pk:
        raise AccountsError("FORBIDDEN_CHANGE", "Only the owner can reset the owner's password.", 400)
    password = temp_password()
    return reset_credentials(actor, user, password=password, ip=ip), password
