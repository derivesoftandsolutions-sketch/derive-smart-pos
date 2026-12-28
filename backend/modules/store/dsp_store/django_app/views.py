import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from ..core import GST_STATES
from . import options, service
from .service import StoreError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


@require_http_methods(["GET", "PATCH"])
def profile(request):
    if request.method == "GET":
        return JsonResponse({"store": service.profile_dict()})
    try:
        row = service.update_profile(getattr(request, "dsp_user", None), _body(request), request.META.get("REMOTE_ADDR", ""))
    except StoreError as exc:
        return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)
    return JsonResponse({"ok": True, "store": row})


@require_GET
def states(request):
    return JsonResponse({"states": [{"code": c, "name": n} for c, n in GST_STATES.items()]})


@require_http_methods(["GET", "PATCH"])
def pos_options(request):
    if request.method == "GET":
        return JsonResponse({"options": options.get_options()})
    try:
        out = options.update_options(getattr(request, "dsp_user", None), _body(request), request.META.get("REMOTE_ADDR", ""))
    except StoreError as exc:
        return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)
    return JsonResponse({"ok": True, "options": out})
