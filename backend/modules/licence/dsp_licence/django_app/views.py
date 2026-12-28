import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import service
from .service import LicenceError


def _wrap(fn):
    def inner(request, *a, **kw):
        try:
            return fn(request, *a, **kw)
        except LicenceError as exc:
            return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)
    inner.__name__ = fn.__name__
    return inner


def _body(request) -> dict:
    try:
        d = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


@require_GET
def status(request):
    return JsonResponse(service.status())


@_wrap
@require_POST
def activate(request):
    return JsonResponse(service.activate(request.dsp_user, str(_body(request).get("key", "")), request.META.get("REMOTE_ADDR", "")))


@_wrap
@require_POST
def sync(request):
    return JsonResponse(service.sync(request.dsp_user, ip=request.META.get("REMOTE_ADDR", "")))


@require_POST
def tick(request):
    return JsonResponse(service.tick())


@require_GET
def notices(request):
    return JsonResponse({"notices": service.notices()})


@_wrap
@require_POST
def read(request, pk):
    service.mark_read(pk)
    return JsonResponse({"ok": True})
