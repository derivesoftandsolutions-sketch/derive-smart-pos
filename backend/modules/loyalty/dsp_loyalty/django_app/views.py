import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import service
from .service import LoyaltyError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _error(exc: LoyaltyError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _valid(customer_id) -> bool:
    import uuid
    try:
        uuid.UUID(str(customer_id))
        return True
    except ValueError:
        return False


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse(service.get_settings())
    try:
        return JsonResponse(service.update_settings(getattr(request, "dsp_user", None), _body(request), _ip(request)))
    except LoyaltyError as exc:
        return _error(exc)


@require_GET
def account(request, customer_id):
    if not _valid(customer_id):
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That customer does not exist."}, status=404)
    return JsonResponse({"balance": service.balance(customer_id), "entries": service.history(customer_id)})


@require_POST
def adjust(request, customer_id):
    if not _valid(customer_id):
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That customer does not exist."}, status=404)
    try:
        e = service.adjust(getattr(request, "dsp_user", None), customer_id, _body(request), _ip(request))
    except LoyaltyError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "entry": service.entry_dict(e), "balance": service.balance(customer_id)})
