import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import conf, service
from .service import SalesError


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


def _can(request, permission: str) -> bool:
    user = _actor(request)
    return user is None or user.can(permission)  # sign-in off (tests): everything is allowed


def _error(exc: SalesError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _missing() -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That bill does not exist."}, status=404)


def _int(request, name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(request.GET.get(name, default))))
    except ValueError:
        return default


def _own_only(request) -> str:
    """People who may not see reports see only the bills they made themselves."""
    user = _actor(request)
    return "" if _can(request, "reports.view") or user is None else str(user.id)


@require_GET
def summary_view(request):
    from .summary import summary
    return JsonResponse(summary(cashier_id=_own_only(request), with_profit=_can(request, "catalog.edit")))


@require_http_methods(["GET", "POST"])
def invoices(request):
    if request.method == "GET":
        rows, total = service.list_invoices(
            q=request.GET.get("q", "").strip()[:40], status=request.GET.get("status", ""), day_from=request.GET.get("from", ""),
            day_to=request.GET.get("to", ""), cashier_id=_own_only(request), limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
        return JsonResponse({"invoices": [service.invoice_dict(i, lines=False) for i in rows], "total": total})
    if (stop := conf.billing_gate(request)):
        return JsonResponse({"ok": False, "code": "BILLING_BLOCKED", "message": stop}, status=409)
    try:
        inv = service.create_invoice(_actor(request), _body(request), _ip(request), can_discount=_can(request, "discounts.apply"), can_credit=_can(request, "customers.use"), counter=conf.counter(request))
    except SalesError as exc:
        return _error(exc)
    inv = service.get_invoice(inv.pk)
    return JsonResponse({"ok": True, "invoice": service.invoice_dict(inv, _can(request, "catalog.edit"))}, status=201)


@require_GET
def invoice_detail(request, invoice_id):
    inv = service.get_invoice(invoice_id)
    own = _own_only(request)
    if inv is None or (own and inv.cashier_id != own):
        return _missing()
    return JsonResponse({"invoice": service.invoice_dict(inv, _can(request, "catalog.edit"))})


@require_POST
def invoice_cancel(request, invoice_id):
    inv = service.get_invoice(invoice_id)
    if inv is None:
        return _missing()
    try:
        inv = service.cancel_invoice(_actor(request), inv, _body(request).get("reason"), _ip(request))
    except SalesError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "invoice": service.invoice_dict(service.get_invoice(inv.pk), _can(request, "catalog.edit"))})


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse({"settings": service.get_settings()})
    try:
        return JsonResponse({"ok": True, "settings": service.update_settings(_actor(request), _body(request), _ip(request))})
    except SalesError as exc:
        return _error(exc)
