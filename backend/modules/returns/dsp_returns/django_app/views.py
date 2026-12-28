import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from dsp_sales.django_app import service as sales

from . import service
from .service import ReturnsError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _actor(request):
    return getattr(request, "dsp_user", None)


def _error(exc: ReturnsError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _int(request, name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(request.GET.get(name, default))))
    except ValueError:
        return default


def _missing(what: str) -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": f"That {what} does not exist."}, status=404)


@require_GET
def lookup(request):
    """Find a bill by number and show what can still come back."""
    inv = service.find_invoice(request.GET.get("number", ""))
    if inv is None:
        return _missing("bill")
    return JsonResponse({"bill": service.returnable(inv), "returns": [service.return_dict(r, lines=False) for r in service.for_invoice(inv.id)]})


@require_http_methods(["GET", "POST"])
def returns(request):
    if request.method == "GET":
        rows, total = service.list_returns(q=request.GET.get("q", "").strip()[:40], invoice_id=request.GET.get("invoice", ""),
                                           limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
        return JsonResponse({"returns": [service.return_dict(r, lines=False) for r in rows], "total": total})
    data = _body(request)
    inv = sales.get_invoice(data.get("invoice_id"))
    if inv is None:
        return _missing("bill")
    try:
        ret = service.create_return(_actor(request), inv, data, _ip(request))
    except ReturnsError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "return": service.return_dict(service.get_return(ret.pk))}, status=201)


@require_GET
def return_detail(request, return_id):
    ret = service.get_return(return_id)
    return JsonResponse({"return": service.return_dict(ret)}) if ret else _missing("credit note")


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse(service.get_settings())
    try:
        return JsonResponse(service.update_settings(_actor(request), _body(request), _ip(request)))
    except ReturnsError as exc:
        return _error(exc)
