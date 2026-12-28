"""The guard. Every /api/ request passes here: who is it, and is that person allowed this route?

Deny by default: a route with no rule is refused. Authentication is always read (so views can see the user),
but blocking only happens while ACCOUNTS_ENFORCE is on (it is, unless a developer turns it off).
"""
from django.http import JsonResponse

from ..core import UNSAFE_METHODS, allows, decide
from . import conf, service

# a person who must choose a new password may only do this until they have
ALLOWED_WHILE_CHANGING_PASSWORD = ("/api/accounts/password", "/api/accounts/session", "/api/accounts/logout")


def _deny(status: int, code: str, message: str) -> JsonResponse:
    return JsonResponse({"error": message, "code": code}, status=status)


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _token(request) -> tuple[str, str]:
    header = request.META.get("HTTP_AUTHORIZATION", "")
    if header[:7].lower() == "bearer ":
        return header[7:].strip(), "bearer"
    cookie = request.COOKIES.get(conf.cookie_name(), "")
    return cookie, "cookie" if cookie else ""


class AccountsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.dsp_user = None
        request.dsp_session = None
        request.dsp_via = ""
        if not request.path.startswith(conf.api_prefix()):
            return self.get_response(request)  # the web page itself is public; its data is not

        raw, via = _token(request)
        found = service.authenticate_token(raw) if raw else None
        if found:
            request.dsp_user, request.dsp_session = found
            request.dsp_via = via
        if not conf.enforce():
            return self.get_response(request)

        decision = decide(request.path, request.method, conf.routes())
        if decision.kind == "bad_path":
            return _deny(400, "BAD_PATH", "Bad request path.")
        # A page on another site cannot add an Authorization or a custom header, so either one proves the caller
        # is our own app (or a program holding a token), not a hidden form in some other tab.
        has_bearer = request.META.get("HTTP_AUTHORIZATION", "")[:7].lower() == "bearer "
        if request.method in UNSAFE_METHODS and not has_bearer and not request.META.get(conf.client_header_meta()):
            return _deny(403, "CLIENT_HEADER_MISSING", "This request did not come from the app.")
        if decision.kind == "public":
            return self.get_response(request)

        user = request.dsp_user
        if user is None:
            return _deny(401, "LOGIN_REQUIRED", "Please sign in.")
        if user.must_change_password and not request.path.rstrip("/").startswith(ALLOWED_WHILE_CHANGING_PASSWORD):
            return _deny(403, "PASSWORD_CHANGE_REQUIRED", "Choose a new password before you continue.")
        if decision.kind == "login":
            return self.get_response(request)
        if decision.kind == "permission" and allows(user.permissions(), decision.permission):
            return self.get_response(request)

        reason = "no rule for this route" if decision.kind == "no_rule" else decision.permission
        conf.audit("auth.denied", actor=user, detail={"method": request.method, "path": request.path[:200],
                                                     "needs": reason}, ip=_ip(request))
        return _deny(403, "FORBIDDEN", "You are not allowed to do this.")
