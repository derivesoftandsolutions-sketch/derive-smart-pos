import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import service
from .service import ShiftsError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _user(request):
    return getattr(request, "dsp_user", None)


def _can(request, permission: str) -> bool:
    user = _user(request)
    return user is None or user.can(permission)


def _error(exc: ShiftsError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _need_user(request):
    """A shift belongs to a signed-in person."""
    user = _user(request)
    if user is None:
        raise ShiftsError("NO_USER", "Sign in to use shifts.", 401)
    return user


def _int(request, name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(request.GET.get(name, default))))
    except ValueError:
        return default


@require_GET
def current(request):
    try:
        user = _need_user(request)
    except ShiftsError as exc:
        return _error(exc)
    s = service.open_shift(user)
    return JsonResponse({"shift": service.shift_dict(service.get_shift(s.pk)) if s else None})


@require_POST
def open_(request):
    try:
        s = service.start(_need_user(request), _body(request), _ip(request))
    except ShiftsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "shift": service.shift_dict(service.get_shift(s.pk))}, status=201)


@require_POST
def move(request):
    try:
        user = _need_user(request)
        service.add_move(user, _body(request), _ip(request))
    except ShiftsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "shift": service.shift_dict(service.get_shift(service.open_shift(user).pk))}, status=201)


@require_POST
def close(request):
    try:
        s = service.close(_need_user(request), _body(request), _ip(request))
    except ShiftsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "shift": service.shift_dict(service.get_shift(s.pk))})


@require_GET
def shifts(request):
    """A person sees their own shifts; someone with reports.view sees everyone's (and can filter by person)."""
    user = _user(request)
    everyone = _can(request, "reports.view")
    who = request.GET.get("user", "") if everyone else (str(user.id) if user else "")
    rows, total = service.list_shifts(user_id=who, status=request.GET.get("status", ""), limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
    return JsonResponse({"shifts": [service.shift_dict(s, detail=False) for s in rows], "total": total})


@require_GET
def shift_detail(request, shift_id):
    s = service.get_shift(shift_id)
    user = _user(request)
    if s is None or (not _can(request, "reports.view") and (user is None or s.user_id != str(user.id))):
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That shift does not exist."}, status=404)
    return JsonResponse({"shift": service.shift_dict(s)})


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse(service.get_settings())
    try:
        return JsonResponse(service.update_settings(_user(request), _body(request), _ip(request)))
    except ShiftsError as exc:
        return _error(exc)
