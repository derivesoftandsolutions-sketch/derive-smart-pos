import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from . import service
from .service import KINDS, MastersError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _actor(request):
    return getattr(request, "dsp_user", None)  # set by the host's sign-in middleware; None when it is switched off


def _error(exc: MastersError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


@require_http_methods(["GET", "POST"])
def collection(request, kind):
    spec = KINDS[kind]
    if request.method == "GET":
        rows = service.list_rows(spec, request.GET.get("active", "1"))
        return JsonResponse({kind: [spec.to_dict(r) for r in rows]})
    try:
        obj = service.create(kind, _actor(request), _body(request), _ip(request))
    except MastersError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, spec.singular: spec.to_dict(obj)}, status=201)


@require_http_methods(["GET", "PATCH"])
def item(request, kind, item_id):
    spec = KINDS[kind]
    obj = spec.model.objects.filter(pk=item_id).first() if service.valid_id(item_id) else None
    if obj is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": f"That {spec.singular} does not exist."}, status=404)
    if request.method == "PATCH":
        try:
            obj = service.update(kind, _actor(request), obj, _body(request), _ip(request))
        except MastersError as exc:
            return _error(exc)
    return JsonResponse({"ok": True, spec.singular: spec.to_dict(obj)})
