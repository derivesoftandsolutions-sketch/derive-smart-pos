import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from . import service
from .service import OilError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _fail(exc: OilError):
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _ctx(request):
    return getattr(request, "dsp_user", None), request.META.get("REMOTE_ADDR", "")


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    try:
        if request.method == "GET":
            return JsonResponse(service.get_settings())
        actor, ip = _ctx(request)
        return JsonResponse(service.update_settings(actor, _body(request), ip))
    except OilError as exc:
        return _fail(exc)


@require_http_methods(["GET", "POST"])
def batches_view(request):
    try:
        actor, ip = _ctx(request)
        if request.method == "POST":
            return JsonResponse({"batch": service.batch_dict(service.create_batch(actor, _body(request), ip))}, status=201)
        service.require_on()
        g = request.GET
        return JsonResponse(service.list_batches(state=g.get("state", ""), q=g.get("q", ""), limit=min(200, max(1, int(g.get("limit", "50") or 50))),
                                                 offset=max(0, int(g.get("offset", "0") or 0))))
    except OilError as exc:
        return _fail(exc)
    except ValueError:
        return JsonResponse({"ok": False, "code": "BAD_PAGE", "message": "Bad page numbers."}, status=400)


@require_http_methods(["GET"])
def batch_view(request, pk):
    try:
        service.require_on()
    except OilError as exc:
        return _fail(exc)
    b = service.get_batch(pk)
    if b is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "No such batch."}, status=404)
    return JsonResponse({"batch": service.batch_dict(b)})


@require_http_methods(["POST"])
def cancel_view(request, pk):
    b = service.get_batch(pk)
    if b is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "No such batch."}, status=404)
    try:
        actor, ip = _ctx(request)
        return JsonResponse({"batch": service.batch_dict(service.cancel_batch(actor, b, ip))})
    except OilError as exc:
        return _fail(exc)
