import csv
import re

from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET

from ..core import GROUPS, REPORTS, csv_lines, table_lines
from . import conf, dayend, inventory, reorder as reorder_mod, service

KEY = "reports"
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def _user(request):
    return getattr(request, "dsp_user", None)


def _can(request, permission: str) -> bool:
    user = _user(request)
    return user is None or user.can(permission)  # sign-in off (tests): everything is allowed


def _locked() -> JsonResponse | None:
    if conf.feature_allowed(KEY):
        return None
    return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Reports are not included in your plan."}, status=403)


def _data(request) -> dict:
    group = request.GET.get("group", "day")
    user = _user(request)
    return service.ledger(day_from=request.GET.get("from", ""), day_to=request.GET.get("to", ""), group=group if group in GROUPS else "day",
                          cashier_id="" if user is None or user.can("reports.view") else str(user.id), with_profit=_can(request, "catalog.edit"))


@require_GET
def ledger(request):
    return _locked() or JsonResponse(_data(request))


@require_GET
def ledger_csv(request):
    if (locked := _locked()):
        return locked
    d = _data(request)
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="ledger-{d["group"]}-{d["from"]}-to-{d["to"]}.csv"'
    resp.write("﻿")  # so Excel reads the file as UTF-8
    writer = csv.writer(resp)
    for line in csv_lines(d["rows"], d["group"], "profit_paise" in d["totals"]):
        writer.writerow([_safe(c) for c in line])
    return resp


def _csv(name: str, lines: list[list[str]]) -> HttpResponse:
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    resp.write("\ufeff")
    writer = csv.writer(resp)
    for line in lines:
        writer.writerow([_safe(c) for c in line])
    return resp


def _kind(request) -> str:
    g = request.GET.get("group", "day")
    return g if g in ("day", "supplier", "item") else "day"


def _stock(request) -> dict:
    return inventory.stock(with_cost=_can(request, "catalog.edit"), only_low=request.GET.get("low") == "1")


def _purchases(request) -> dict:
    return inventory.purchases(day_from=request.GET.get("from", ""), day_to=request.GET.get("to", ""), group=_kind(request))


def _expenses(request) -> dict | JsonResponse:
    if not conf.feature_allowed("expenses"):
        return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Expenses are not included in your plan."}, status=403)
    return inventory.daily_expenses(day_from=request.GET.get("from", ""), day_to=request.GET.get("to", ""))


@require_GET
def stock(request):
    return _locked() or JsonResponse(_stock(request))


@require_GET
def stock_csv(request):
    if (locked := _locked()):
        return locked
    d = _stock(request)
    return _csv("stock", table_lines(REPORTS["stock"], d["rows"], hide=() if "value_paise" in d["totals"] else ("cost_paise", "value_paise")))


@require_GET
def purchases(request):
    return _locked() or JsonResponse(_purchases(request))


@require_GET
def purchases_csv(request):
    if (locked := _locked()):
        return locked
    d = _purchases(request)
    return _csv(f"purchases-{d['group']}-{d['from']}-to-{d['to']}", table_lines(REPORTS[f"purchases:{d['group']}"], d["rows"]))


@require_GET
def expenses(request):
    if (locked := _locked()):
        return locked
    d = _expenses(request)
    return d if isinstance(d, JsonResponse) else JsonResponse(d)


@require_GET
def expenses_csv(request):
    if (locked := _locked()):
        return locked
    d = _expenses(request)
    return d if isinstance(d, JsonResponse) else _csv(f"expenses-per-day-{d['from']}-to-{d['to']}", table_lines(REPORTS["expenses"], d["rows"]))


def _safe(cell: str) -> str:
    """A cell that starts with = + - @ would run as a formula in a spreadsheet; item names come from users."""
    return "'" + cell if cell[:1] in ("=", "+", "@", "-", "\t", "\r") and not NUMBER.match(cell) else cell


def _day_end(request) -> dict:
    return dayend.day_end(request.GET.get("date", ""), with_profit=_can(request, "catalog.edit"))


@require_GET
def day_end(request):
    return _locked() or JsonResponse(_day_end(request))


@require_GET
def day_end_csv(request):
    if (locked := _locked()):
        return locked
    d = _day_end(request)
    return _csv(f"day-end-{d['date']}", dayend.csv_lines(d))


def _reorder(request) -> dict:
    return reorder_mod.reorder(with_cost=_can(request, "catalog.edit"))


@require_GET
def reorder(request):
    return _locked() or JsonResponse(_reorder(request))


@require_GET
def reorder_csv(request):
    if (locked := _locked()):
        return locked
    return _csv("reorder", reorder_mod.csv_lines(_reorder(request)))
