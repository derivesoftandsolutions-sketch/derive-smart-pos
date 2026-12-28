import datetime
import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST

from . import conf, service
from .service import PurchasesError, entry_dict, purchase_dict, supplier_dict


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


def _date(value):
    try:
        return datetime.date.fromisoformat(value) if value else None
    except ValueError:
        return None


def _err(exc: PurchasesError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _locked():
    if conf.feature_allowed():
        return None
    return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Purchases and suppliers are not included in your plan."}, status=403)


def _missing(what: str) -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": f"That {what} does not exist."}, status=404)


def _account(s) -> dict:
    s.refresh_from_db()
    return {"ok": True, "supplier": supplier_dict(s), "entries": [entry_dict(e) for e in service.statement(s)]}


@require_http_methods(["GET", "POST"])
def purchases(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        rows, total = service.list_purchases(q=request.GET.get("q", "").strip()[:40], supplier=request.GET.get("supplier", ""), kind=request.GET.get("kind", ""), start=_date(request.GET.get("from")),
                                             end=_date(request.GET.get("to")), limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
        return JsonResponse({"purchases": [purchase_dict(p, False) for p in rows], "total": total})
    try:
        return JsonResponse({"ok": True, "purchase": purchase_dict(service.create_purchase(_actor(request), _body(request), _ip(request)))}, status=201)
    except PurchasesError as exc:
        return _err(exc)


@require_POST
def production(request):
    if (locked := _locked()):
        return locked
    try:
        return JsonResponse({"ok": True, "purchase": purchase_dict(service.create_purchase(_actor(request), _body(request), _ip(request), kind="production"))}, status=201)
    except PurchasesError as exc:
        return _err(exc)


@require_http_methods(["GET"])
def purchase_detail(request, purchase_id):
    if (locked := _locked()):
        return locked
    p = service.get_purchase(purchase_id)
    return JsonResponse({"purchase": purchase_dict(p)}) if p else _missing("purchase")


@require_POST
def cancel(request, purchase_id):
    if (locked := _locked()):
        return locked
    p = service.get_purchase(purchase_id)
    if p is None:
        return _missing("purchase")
    try:
        p = service.cancel_purchase(_actor(request), p, _body(request).get("reason"), _ip(request))
    except PurchasesError as exc:
        return _err(exc)
    return JsonResponse({"ok": True, "purchase": purchase_dict(service.get_purchase(p.pk))})


@require_http_methods(["GET", "POST"])
def suppliers(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        rows, total, owed = service.list_suppliers(q=request.GET.get("q", "").strip()[:40], due=request.GET.get("due") == "1", active=request.GET.get("active", "1"),
                                                   limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
        return JsonResponse({"suppliers": [supplier_dict(s) for s in rows], "total": total, "total_due_paise": owed})
    try:
        return JsonResponse({"ok": True, "supplier": supplier_dict(service.create_supplier(_actor(request), _body(request), _ip(request)))}, status=201)
    except PurchasesError as exc:
        return _err(exc)


@require_http_methods(["GET", "PATCH"])
def supplier_detail(request, supplier_id):
    if (locked := _locked()):
        return locked
    s = service.get_supplier(supplier_id)
    if s is None:
        return _missing("supplier")
    if request.method == "PATCH":
        try:
            s = service.update_supplier(_actor(request), s, _body(request), _ip(request))
        except PurchasesError as exc:
            return _err(exc)
    return JsonResponse({"supplier": supplier_dict(s), "entries": [entry_dict(e) for e in service.statement(s)]})


def _account_action(fn):
    @require_POST
    def view(request, supplier_id):
        if (locked := _locked()):
            return locked
        s = service.get_supplier(supplier_id)
        if s is None:
            return _missing("supplier")
        try:
            fn(_actor(request), s, _body(request), _ip(request))
        except PurchasesError as exc:
            return _err(exc)
        return JsonResponse(_account(s))
    return view


supplier_payment = _account_action(service.pay_supplier)
supplier_adjust = _account_action(service.adjust_supplier)
