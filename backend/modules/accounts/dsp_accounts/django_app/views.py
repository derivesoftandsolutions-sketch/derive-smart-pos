import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import conf, service
from .decorators import login_required_json, permission_required
from .models import User
from .service import AccountsError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _text(body: dict, key: str) -> str:
    value = body.get(key, "")
    return value if isinstance(value, str) else ""


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _error(exc: AccountsError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _with_cookie(request, user, raw: str, status: int = 200) -> JsonResponse:
    response = JsonResponse({"ok": True, "user": service.user_dict(user)}, status=status)
    max_age = int(conf.session_hours() * 3600)
    response.set_cookie(conf.cookie_name(), raw, max_age=max_age, httponly=True, samesite="Strict",
                        secure=conf.cookie_secure(), path="/")
    return response


@require_GET
def session(request):
    """Public. Tells the page what to show: create the owner, sign in, or the app."""
    user = request.dsp_user
    return JsonResponse({"needs_setup": service.needs_setup(), "auth_enforced": conf.enforce(), "developer_mode": conf.developer_mode(),
                         "user": service.user_dict(user) if user else None})


@require_POST
def setup(request):
    """Public, and works exactly once: creates the owner (an admin) and signs them in."""
    body = _body(request)
    if conf.verify_owner_email():
        from . import recovery, verification as ver
        try:
            ver.throttle(request, "register")
            user, code = recovery.register_owner(_text(body, "email"), _text(body, "display_name"), _text(body, "password"), _ip(request))
        except AccountsError as exc:
            return _error(exc)
        sent = ver.send_verification(user.email, user.display_name, code)
        extra = {"dev_code": code} if conf.show_dev_code() else {}
        return JsonResponse({"ok": True, "verify": True, "email": user.email, "sent": sent, "expires_minutes": conf.code_minutes(), **extra}, status=201)
    try:
        user = service.create_owner(_text(body, "email"), _text(body, "display_name"), _text(body, "password"), _ip(request))
        raw, _ = service.start_session(user, _ip(request), request.META.get("HTTP_USER_AGENT", ""))
    except AccountsError as exc:
        return _error(exc)
    return _with_cookie(request, user, raw, status=201)


@require_POST
def login(request):
    body = _body(request)
    mode = "pin" if _text(body, "mode") == "pin" else "password"
    secret = _text(body, "pin" if mode == "pin" else "password")
    try:
        door = "developer" if _text(body, "as") == "developer" else "user"
        check = conf.login_gate()
        user, raw = service.login(_text(body, "email"), secret, mode, _ip(request), request.META.get("HTTP_USER_AGENT", ""), door,
                                  gate=(lambda u: check(request, u)) if check else None)
    except AccountsError as exc:
        return _error(exc)
    return _with_cookie(request, user, raw)


@require_POST
def dev_login(request):
    """Public, but answers only while developer mode is on: one-click sign-in for the developer, {"as": "developer"}. Nobody else has one."""
    body = _body(request)
    if _text(body, "as") != "developer" and conf.developer_mode():
        return _error(AccountsError("NOT_ALLOWED", "Only the developer can sign in with one click. Everyone else uses an email and password.", 403))
    try:
        user, raw = service.quick_login(_ip(request), request.META.get("HTTP_USER_AGENT", ""))
    except AccountsError as exc:
        return _error(exc)
    return _with_cookie(request, user, raw)


@require_POST
@login_required_json
def logout(request):
    service.logout(request.dsp_user, request.dsp_session, _ip(request))
    response = JsonResponse({"ok": True})
    response.delete_cookie(conf.cookie_name(), path="/", samesite="Strict")
    return response


@require_POST
@login_required_json
def password(request):
    body = _body(request)
    try:
        service.change_password(request.dsp_user, request.dsp_session, _text(body, "current"), _text(body, "new"), _ip(request))
    except AccountsError as exc:
        return _error(exc)
    user = User.objects.get(pk=request.dsp_user.pk)
    return JsonResponse({"ok": True, "user": service.user_dict(user)})


@require_POST
@login_required_json
def email(request):
    body = _body(request)
    try:
        user = service.change_own_email(request.dsp_user, _text(body, "password"), _text(body, "email"), _ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "user": service.user_dict(user)})


@require_http_methods(["GET", "POST"])
@permission_required("users.manage")
def users(request):
    if request.method == "GET":
        rows = User.objects.exclude(access_requested=True).order_by("-is_owner", "role", "email")   # people waiting for approval have their own list
        if request.dsp_user is None or request.dsp_user.role != "developer":
            rows = rows.exclude(role="developer")  # a shop never sees the developer account
        return JsonResponse({"users": [service.user_dict(u) for u in rows], "limits": conf.role_limits()})
    body = _body(request)
    try:
        user = service.create_user(
            request.dsp_user, email=_text(body, "email"), display_name=_text(body, "display_name"),
            role=_text(body, "role"), password=_text(body, "password"), pin=_text(body, "pin"),
            can_cancel_bill=body.get("can_cancel_bill") is True, ip=_ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "user": service.user_dict(user)}, status=201)


@require_http_methods(["GET", "POST"])
@permission_required("users.manage")
def cashiers(request):
    """GET ?name=Sam -> what the next login id will look like. POST {name, can_cancel_bill} -> makes the cashier, answers once with the password."""
    if request.method == "GET":
        return JsonResponse(service.cashier_preview(request.GET.get("name", "")))
    body = _body(request)
    try:
        user, password = service.create_cashier(request.dsp_user, name=_text(body, "name"), can_cancel_bill=body.get("can_cancel_bill") is True, ip=_ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "user": service.user_dict(user), "password": password}, status=201)


def _target(request, user_id):
    target = User.objects.filter(pk=user_id).first()
    if target is not None and target.role == "developer" and (request.dsp_user is None or request.dsp_user.role != "developer"):
        return None  # as if it did not exist
    return target


@require_http_methods(["PATCH"])
@permission_required("users.manage")
def user_detail(request, user_id):
    target = _target(request, user_id)
    if target is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "No such user."}, status=404)
    body = _body(request)
    try:
        target = service.update_user(
            request.dsp_user, target, display_name=body.get("display_name") if isinstance(body.get("display_name"), str) else None,
            email=body.get("email") if isinstance(body.get("email"), str) else None,
            role=body.get("role") if isinstance(body.get("role"), str) else None,
            is_active=body["is_active"] if isinstance(body.get("is_active"), bool) else None,
            can_cancel_bill=body["can_cancel_bill"] if isinstance(body.get("can_cancel_bill"), bool) else None,
            ip=_ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "user": service.user_dict(target)})


@require_POST
@permission_required("users.manage")
def user_reset(request, user_id):
    target = _target(request, user_id)
    if target is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "No such user."}, status=404)
    body = _body(request)
    try:
        if body.get("generate") is True:
            target, password = service.new_password(request.dsp_user, target, _ip(request))
            return JsonResponse({"ok": True, "user": service.user_dict(target), "password": password})
        target = service.reset_credentials(request.dsp_user, target, password=_text(body, "password"),
                                           pin=_text(body, "pin"), ip=_ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "user": service.user_dict(target)})


@require_POST
@permission_required("users.manage")
def user_unlock(request, user_id):
    target = _target(request, user_id)
    if target is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "No such user."}, status=404)
    return JsonResponse({"ok": True, "user": service.user_dict(service.unlock_user(request.dsp_user, target, _ip(request)))})
