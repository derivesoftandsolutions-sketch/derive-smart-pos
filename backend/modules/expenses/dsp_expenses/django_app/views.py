import json

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from ..core import month_of
from . import conf, service
from .service import ExpensesError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


@require_http_methods(["GET", "PUT"])
def sheet(request):
    if not conf.feature_allowed("expenses"):
        return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Expenses are not included in your plan."}, status=403)
    try:
        if request.method == "GET":
            return JsonResponse(service.get_sheet(request.GET.get("month") or month_of(timezone.localdate())))
        body = _body(request)
        return JsonResponse({"ok": True, **service.save_sheet(getattr(request, "dsp_user", None), body.get("month"), body.get("sheet"), request.META.get("REMOTE_ADDR", ""))})
    except ExpensesError as exc:
        return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)
