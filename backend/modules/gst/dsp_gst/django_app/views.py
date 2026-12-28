import json

from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods

from . import exports, service
from .service import GstError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _fail(exc: GstError):
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse(service.get_settings())
    try:
        return JsonResponse(service.update_settings(getattr(request, "dsp_user", None), _body(request), request.META.get("REMOTE_ADDR", "")))
    except GstError as exc:
        return _fail(exc)


@require_http_methods(["GET"])
def report_view(request):
    try:
        return JsonResponse(service.report(request.GET.get("from", ""), request.GET.get("to", "")))
    except GstError as exc:
        return _fail(exc)


@require_http_methods(["GET"])
def export_view(request):
    name = request.GET.get("table", "")
    if name not in exports.TABLES:
        return JsonResponse({"ok": False, "code": "BAD_TABLE", "message": "Choose a table to download."}, status=400)
    try:
        rep = service.report(request.GET.get("from", ""), request.GET.get("to", ""))
    except GstError as exc:
        return _fail(exc)
    resp = HttpResponse(exports.table_csv(name, rep), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="gstr1-{name}-{rep["period"]["from"]}-to-{rep["period"]["to"]}.csv"'
    return resp


# ---- sending the period's bills to the CA ----
from . import ca_service  # noqa: E402
from ..core.ca import last_period  # noqa: E402


@require_http_methods(["GET", "PATCH"])
def ca_config_view(request):
    try:
        if request.method == "GET":
            return JsonResponse(ca_service.get_config())
        return JsonResponse(ca_service.update_config(getattr(request, "dsp_user", None), _body(request), request.META.get("REMOTE_ADDR", "")))
    except GstError as exc:
        return _fail(exc)


@require_http_methods(["GET"])
def ca_status_view(request):
    return JsonResponse(ca_service.status(actor=getattr(request, "dsp_user", None)))


def _due_period() -> dict:
    from django.utils import timezone
    return last_period(timezone.localdate(), service.get_settings()["filing"])


@require_http_methods(["POST"])
def ca_send_view(request):
    try:
        return JsonResponse(ca_service.send(getattr(request, "dsp_user", None), _due_period(), request.META.get("REMOTE_ADDR", "")))
    except GstError as exc:
        return _fail(exc)


@require_http_methods(["POST"])
def ca_mark_view(request):
    ca_service.mark_sent(getattr(request, "dsp_user", None), _due_period()["key"], request.META.get("REMOTE_ADDR", ""), how="whatsapp or by hand")
    return JsonResponse(ca_service.status())


@require_http_methods(["GET"])
def ca_zip_view(request):
    try:
        if request.GET.get("from"):
            a, b = service._period(request.GET.get("from"), request.GET.get("to"))
        else:
            per = _due_period()
            a, b = per["from"], per["to"]
        data, _ = ca_service.build_zip(a, b)
    except GstError as exc:
        return _fail(exc)
    resp = HttpResponse(data, content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="bills-{a}-to-{b}.zip"'
    return resp
