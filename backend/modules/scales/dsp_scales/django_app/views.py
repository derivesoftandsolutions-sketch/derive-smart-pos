import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from . import helper, service
from .service import ScalesError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse(service.get_settings())
    try:
        return JsonResponse(service.update_settings(getattr(request, "dsp_user", None), _body(request), request.META.get("REMOTE_ADDR", "")))
    except ScalesError as exc:
        return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _fail(exc: ScalesError):
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _token(request) -> str:
    return request.META.get("HTTP_X_SCALE_TOKEN", "")


@require_http_methods(["POST"])
def helper_token_view(request):
    """The manager makes (or replaces) the helper's token. It is shown once."""
    try:
        return JsonResponse({"token": helper.make_token(getattr(request, "dsp_user", None), request.META.get("REMOTE_ADDR", ""))})
    except ScalesError as exc:
        return _fail(exc)


@require_http_methods(["GET", "POST"])
def live_view(request):
    """POST: the helper program sends lines (token). GET: a billing screen collects lines newer than ?after=."""
    if request.method == "GET":
        try:
            after = max(0, int(request.GET.get("after", "0")))
        except ValueError:
            after = 0
        return JsonResponse(helper.live(after))
    body = _body(request)
    try:
        return JsonResponse({"ok": True, "kept": helper.push(_token(request), body.get("lines"), body.get("port", ""))})
    except ScalesError as exc:
        return _fail(exc)


@require_http_methods(["GET"])
def helper_config_view(request):
    try:
        return JsonResponse(helper.helper_config(_token(request)))
    except ScalesError as exc:
        return _fail(exc)
