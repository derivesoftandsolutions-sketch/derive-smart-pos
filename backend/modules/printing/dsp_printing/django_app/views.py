import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from dsp_sales.django_app import service as sales

from . import service, transport
from .service import PrintingError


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


def _error(exc: PrintingError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _invoice_for(request, invoice_id):
    """The bill as a dict, or None. A cashier may only print their own bills (same rule as the Invoices page)."""
    inv = sales.get_invoice(invoice_id)
    user = _actor(request)
    if inv is None or (user is not None and not user.can("reports.view") and inv.cashier_id != str(user.id)):
        return None
    return sales.invoice_dict(inv)


def _missing() -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That bill does not exist."}, status=404)


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse({"settings": service.get_settings()})
    try:
        return JsonResponse({"ok": True, "settings": service.update_settings(_actor(request), _body(request), _ip(request))})
    except PrintingError as exc:
        return _error(exc)


@require_GET
def devices(request):
    return JsonResponse(service.devices())


@require_POST
def test_print(request):
    try:
        return JsonResponse({"ok": True, **service.print_test(_actor(request), _ip(request))})
    except PrintingError as exc:
        return _error(exc)


@require_POST
def cut_test(request):
    try:
        return JsonResponse({"ok": True, **service.test_cut(_actor(request), str(_body(request).get("mode", "")), _ip(request))})
    except PrintingError as exc:
        return _error(exc)


@require_GET
def setup_script(request):
    from django.http import HttpResponse
    resp = HttpResponse(transport.linux_setup_script(), content_type="text/x-shellscript; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="printer-setup.sh"'
    return resp


@require_POST
def drawer(request):
    try:
        return JsonResponse({"ok": True, **service.open_drawer(_actor(request), _ip(request))})
    except PrintingError as exc:
        return _error(exc)


@require_GET
def preview(request, invoice_id):
    inv = _invoice_for(request, invoice_id)
    return _missing() if inv is None else JsonResponse(service.preview(inv))


@require_POST
def print_slip(request):
    try:
        return JsonResponse({"ok": True, **service.print_slip(_actor(request), _body(request), _ip(request))})
    except PrintingError as exc:
        return _error(exc)


@require_POST
def print_invoice(request, invoice_id):
    inv = _invoice_for(request, invoice_id)
    if inv is None:
        return _missing()
    try:
        return JsonResponse({"ok": True, **service.print_receipt(_actor(request), inv, _ip(request))})
    except PrintingError as exc:
        return _error(exc)
