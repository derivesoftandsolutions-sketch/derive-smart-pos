"""Second lock inside the views: even a host that forgot the middleware cannot expose these."""
from functools import wraps

from django.http import JsonResponse

from ..core import allows


def _json(status: int, code: str, message: str) -> JsonResponse:
    return JsonResponse({"ok": False, "code": code, "message": message}, status=status)


def login_required_json(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if getattr(request, "dsp_user", None) is None:
            return _json(401, "LOGIN_REQUIRED", "Please sign in.")
        return view(request, *args, **kwargs)
    return wrapper


def permission_required(permission: str):
    def decorate(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = getattr(request, "dsp_user", None)
            if user is None:
                return _json(401, "LOGIN_REQUIRED", "Please sign in.")
            if not allows(user.permissions(), permission):
                return _json(403, "FORBIDDEN", "You are not allowed to do this.")
            return view(request, *args, **kwargs)
        return wrapper
    return decorate
