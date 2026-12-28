"""What the period cost besides the goods: the monthly expenses (spread over days) and electricity per unit made."""
import calendar
from collections import OrderedDict
from datetime import date, timedelta
from fractions import Fraction

from django.utils import timezone

from dsp_catalog.django_app.models import Product
from dsp_expenses.core import FIXED, FIXED_LABELS, resolve_targets
from dsp_expenses.django_app.service import effective_sheet
from dsp_sales.django_app.models import InvoiceLine


def _round(f: Fraction) -> int:
    return int(f + Fraction(1, 2)) if f >= 0 else -int(-f + Fraction(1, 2))


def _days_by_month(start: date, end: date) -> OrderedDict:
    out: OrderedDict = OrderedDict()
    d = start
    while d <= end:
        out[(d.year, d.month)] = out.get((d.year, d.month), 0) + 1
        d += timedelta(days=1)
    return out


def period_costs(start: date, end: date, active_invoices) -> dict:
    """`active_invoices`: the period's bills that count (not cancelled).
    A monthly amount is spread evenly over the days of its month, so a week costs 7/30 of a 30-day month's rent.
    Per-unit electricity is the charge times the quantity sold from that category, using the sheet of the month of the sale."""
    items: OrderedDict[str, Fraction] = OrderedDict()
    labels: dict[str, str] = {}

    def add(key: str, label: str, amount: Fraction) -> None:
        if amount:
            items[key] = items.get(key, Fraction(0)) + amount
            labels[key] = label

    sheets = {}
    for (y, m), n in _days_by_month(start, end).items():
        month = f"{y:04d}-{m:02d}"
        sheet, _ = effective_sheet(month)
        sheets[month] = sheet
        share = Fraction(n, calendar.monthrange(y, m)[1])
        for key in FIXED:
            add(key, FIXED_LABELS[key], sheet[key] * share)
        for row in sheet["custom"]:
            add("custom:" + row["name"].lower(), row["name"], row["amount_paise"] * share)

    lines = list(InvoiceLine.objects.filter(invoice__in=active_invoices).select_related("invoice"))
    category = {str(pid): (str(cid) if cid else "") for pid, cid in Product.objects.filter(id__in={l.product_id for l in lines}).values_list("id", "category_id")}
    purchase = Fraction(0)
    for l in lines:
        if l.cost_paise is not None:
            purchase += Fraction(l.cost_paise * l.qty_milli, 1000)
        month = timezone.localtime(l.invoice.created_at).strftime("%Y-%m")
        for row in sheets.get(month, {}).get("unit_rates", []):
            if row["category_id"] == category.get(str(l.product_id)):
                add("unit:" + row["category_id"], f"Electricity: {row['name']}", row["rate_paise"] * Fraction(l.qty_milli, 1000))

    out = [{"key": k, "label": labels[k], "amount_paise": _round(v)} for k, v in items.items()]
    return {"items": [i for i in out if i["amount_paise"]], "total_paise": sum(i["amount_paise"] for i in out), "purchase_paise": _round(purchase)}


def period_targets(start: date, end: date, profit_paise: int) -> dict:
    """The shop's targets for these days and how far the profit gets. A monthly amount is spread over the days of its month like the
    expenses are. The profit pays the targets in their listed order: the first is covered first, the rest get what is left."""
    items: OrderedDict[str, Fraction] = OrderedDict()
    names: dict[str, str] = {}
    for (y, m), n in _days_by_month(start, end).items():
        sheet, _ = effective_sheet(f"{y:04d}-{m:02d}")
        share = Fraction(n, calendar.monthrange(y, m)[1])
        for t in resolve_targets(sheet):
            items[t["key"]] = items.get(t["key"], Fraction(0)) + t["monthly_paise"] * share
            names[t["key"]] = t["name"]
    left = max(profit_paise, 0)
    out = []
    for key, amount in items.items():
        want = _round(amount)
        got = min(left, want)
        left -= got
        out.append({"key": key, "name": names[key], "amount_paise": want, "achieved_paise": got, "short_paise": want - got, "covered": got >= want})
    total = sum(i["amount_paise"] for i in out)
    return {"items": out, "total_paise": total, "achieved_paise": total - sum(i["short_paise"] for i in out), "left_paise": left}
