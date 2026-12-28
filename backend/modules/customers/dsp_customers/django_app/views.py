import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import conf, service
from .service import CustomersError, customer_dict, entry_dict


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


def _int(request, name, default, low, high):
    try:
        return max(low, min(high, int(request.GET.get(name, default))))
    except ValueError:
        return default


def _err(exc: CustomersError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _locked():
    if conf.feature_allowed():
        return None
    return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Customers and udhaar are not included in your plan."}, status=403)


def _missing() -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That customer does not exist."}, status=404)


@require_http_methods(["GET", "POST"])
def customers(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        rows, total, owed = service.list_customers(q=request.GET.get("q", "").strip()[:40], due=request.GET.get("due") == "1", active=request.GET.get("active", "1"),
                                                   limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
        return JsonResponse({"customers": [customer_dict(c) for c in rows], "total": total, "total_due_paise": owed})
    try:
        return JsonResponse({"ok": True, "customer": customer_dict(service.create_customer(_actor(request), _body(request), _ip(request)))}, status=201)
    except CustomersError as exc:
        return _err(exc)


@require_http_methods(["GET", "PATCH"])
def customer_detail(request, customer_id):
    if (locked := _locked()):
        return locked
    c = service.get_customer(customer_id)
    if c is None:
        return _missing()
    if request.method == "PATCH":
        try:
            c = service.update_customer(_actor(request), c, _body(request), _ip(request))
        except CustomersError as exc:
            return _err(exc)
    return JsonResponse({"customer": customer_dict(c), "entries": [entry_dict(e) for e in service.statement(c)]})


@require_POST
def payment(request, customer_id):
    if (locked := _locked()):
        return locked
    c = service.get_customer(customer_id)
    if c is None:
        return _missing()
    try:
        service.receive_payment(_actor(request), c, _body(request), _ip(request))
    except CustomersError as exc:
        return _err(exc)
    c.refresh_from_db()
    return JsonResponse({"ok": True, "customer": customer_dict(c), "entries": [entry_dict(e) for e in service.statement(c)]})


@require_POST
def adjust(request, customer_id):
    if (locked := _locked()):
        return locked
    c = service.get_customer(customer_id)
    if c is None:
        return _missing()
    try:
        service.adjust(_actor(request), c, _body(request), _ip(request))
    except CustomersError as exc:
        return _err(exc)
    c.refresh_from_db()
    return JsonResponse({"ok": True, "customer": customer_dict(c), "entries": [entry_dict(e) for e in service.statement(c)]})
