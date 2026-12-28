"""Public endpoints for the email-code flows: verify, resend, forgot, reset. Every answer that could reveal whether an account exists is the same either way."""
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import conf, recovery, verification as ver
from .service import AccountsError
from . import service
from .views import _body, _error, _ip, _text


def _dev(code: str | None) -> dict:
    return {"dev_code": code} if code and conf.show_dev_code() else {}


@require_POST
def verify_email(request):
    body = _body(request)
    try:
        ver.throttle(request, "verify", limit=30)
        recovery.verify_email(_text(body, "email"), body.get("code"), _ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "verified": True})


@require_POST
def resend(request):
    body = _body(request)
    code = None
    try:
        ver.throttle(request, "resend", limit=15)
        code = recovery.resend_verification(_text(body, "email"))
    except AccountsError as exc:
        return _error(exc)          # asking again too soon: say how long to wait
    return JsonResponse({"ok": True, "sent": True, **_dev(code)})


@require_POST
def forgot(request):
    body = _body(request)
    code = None
    try:
        ver.throttle(request, "forgot", limit=15)
        code = recovery.forgot_password(_text(body, "email"))
    except AccountsError as exc:
        if exc.code not in ("TOO_SOON", "TOO_MANY"):
            return _error(exc)      # too often: still the same answer, so nothing is revealed
    return JsonResponse({"ok": True, "sent": True, **_dev(code)})


@require_POST
def reset(request):
    body = _body(request)
    try:
        ver.throttle(request, "reset", limit=30)
        recovery.reset_password(_text(body, "email"), body.get("code"), _text(body, "new_password"), _ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "reset": True})


@require_POST
def request_access(request):
    """Public. Someone asks to join the shop. The same answer whether or not the email is already used."""
    body = _body(request)
    email = _text(body, "email")
    try:
        ver.throttle(request, "request", limit=10)
        user, code = recovery.request_access(email, _text(body, "display_name"), _text(body, "password"), _ip(request))
    except AccountsError as exc:
        return _error(exc)
    sent = ver.send_verification(user.email, user.display_name, code) if user else True
    return JsonResponse({"ok": True, "verify": True, "email": email.strip().lower(), "sent": sent, "expires_minutes": conf.code_minutes(), **_dev(code)}, status=201)


@require_GET
def access_requests(request):
    return JsonResponse({"requests": [service.user_dict(u) for u in recovery.pending_requests()]})


@require_POST
def access_decision(request, user_id):
    body = _body(request)
    try:
        user = recovery.decide_request(request.dsp_user, user_id, _text(body, "action") == "approve", _text(body, "role") or "manager", _ip(request))
    except AccountsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "user": service.user_dict(user)})
