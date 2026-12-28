"""Stock on hand, what was bought, and what each day cost. Reads the catalog, purchases and expenses; changes nothing."""
import calendar
from collections import OrderedDict
from datetime import date, timedelta
from fractions import Fraction

from django.db.models import Count, Sum
from django.utils import timezone

from dsp_catalog.core import is_low
from dsp_catalog.django_app.models import Category, Product
from dsp_catalog.django_app.service import get_settings
from dsp_expenses.core import FIXED, FIXED_LABELS
from dsp_expenses.django_app.service import effective_sheet
from dsp_purchases.django_app.models import Purchase, PurchaseLine
from dsp_sales.django_app.models import Invoice, InvoiceLine

from ..core import PURCHASE_GROUPS, parse_period


def _round(f: Fraction) -> int:
    return int(f + Fraction(1, 2)) if f >= 0 else -int(-f + Fraction(1, 2))


def stock(*, with_cost: bool = False, only_low: bool = False) -> dict:
    """Every item whose stock is tracked, most valuable first. A shop-wide low level applies where an item has none of its own."""
    level = get_settings()["low_stock_default"] * 1000
    names = dict(Category.objects.values_list("id", "name"))
    rows, value, no_cost, low = [], 0, 0, 0
    for p in Product.objects.filter(is_active=True, track_stock=True).order_by("name"):
        is_l = is_low(p.track_stock, p.stock_milli, p.reorder_milli, level)
        row = {"name": p.name, "code": p.code or "", "category": names.get(p.category_id, ""), "unit": p.unit, "stock_milli": p.stock_milli,
               "reorder_milli": p.reorder_milli if p.reorder_milli is not None else level, "low": is_l}
        if with_cost:
            row["cost_paise"] = p.cost_paise
            row["value_paise"] = _round(Fraction(p.cost_paise * max(p.stock_milli, 0), 1000)) if p.cost_paise is not None else None
            value += row["value_paise"] or 0
            no_cost += p.cost_paise is None and p.stock_milli > 0
        low += is_l
        if not only_low or is_l:
            rows.append(row)
    rows.sort(key=lambda r: (-(r.get("value_paise") or 0), r["name"].lower()) if with_cost and not only_low else (r["stock_milli"], r["name"].lower()))
    totals = {"items": len(rows), "low": low}
    if with_cost:
        totals.update(value_paise=value, no_cost=no_cost)
    return {"rows": rows, "totals": totals}


def purchases(*, day_from: str = "", day_to: str = "", group: str = "day") -> dict:
    start, end = parse_period(day_from, day_to, timezone.localdate())
    group = group if group in PURCHASE_GROUPS else "day"
    base = Purchase.objects.filter(status="active", date__gte=start, date__lte=end)
    if group == "item":
        out = [{"name": r["name"], "qty_milli": r["q"] or 0, "total_paise": r["t"] or 0, "avg_cost_paise": _round(Fraction((r["t"] or 0) * 1000, r["q"])) if r["q"] else 0}
               for r in PurchaseLine.objects.filter(purchase__in=base).values("name").annotate(q=Sum("qty_milli"), t=Sum("total_paise")).order_by("-t")]
    else:
        key = "date" if group == "day" else "supplier_name"
        out = []
        for r in base.values(key).annotate(n=Count("id"), t=Sum("total_paise"), p=Sum("paid_paise")):
            name = r[key].isoformat() if group == "day" else (r[key] or "Made in the shop / no supplier")
            out.append({"date" if group == "day" else "name": name, "count": r["n"], "total_paise": r["t"] or 0, "paid_paise": r["p"] or 0, "due_paise": (r["t"] or 0) - (r["p"] or 0)})
        out.sort(key=lambda r: r["date"], reverse=True) if group == "day" else out.sort(key=lambda r: -r["total_paise"])
    agg = base.aggregate(n=Count("id"), t=Sum("total_paise"), p=Sum("paid_paise"))
    totals = {"count": agg["n"] or 0, "total_paise": agg["t"] or 0, "paid_paise": agg["p"] or 0, "due_paise": (agg["t"] or 0) - (agg["p"] or 0)}
    return {"from": start.isoformat(), "to": end.isoformat(), "group": group, "rows": out, "totals": totals}


def daily_expenses(*, day_from: str = "", day_to: str = "") -> dict:
    """What each day cost besides the goods. A monthly amount is cut into day-shares so a month adds up to exactly its amount;
    electricity per unit is the rate times what was sold that day. Newest day first."""
    start, end = parse_period(day_from, day_to, timezone.localdate())
    sheets: dict[str, dict] = {}
    for n in range((end - start).days + 1):
        d = start + timedelta(days=n)
        sheets.setdefault(f"{d.year:04d}-{d.month:02d}", effective_sheet(f"{d.year:04d}-{d.month:02d}")[0])

    category = {str(pid): (str(cid) if cid else "") for pid, cid in Product.objects.values_list("id", "category_id")}
    active = Invoice.objects.filter(status="active", created_at__date__gte=start, created_at__date__lte=end)
    sales = {r["created_at__date"]: r["t"] or 0 for r in active.values("created_at__date").annotate(t=Sum("total_paise"))}
    unit: dict[date, Fraction] = {}
    unit_items: dict[str, tuple[str, Fraction]] = {}
    for line in InvoiceLine.objects.filter(invoice__in=active).select_related("invoice"):
        day = timezone.localtime(line.invoice.created_at).date()
        for row in sheets[f"{day.year:04d}-{day.month:02d}"].get("unit_rates", []):
            if row["category_id"] == category.get(str(line.product_id)):
                amount = row["rate_paise"] * Fraction(line.qty_milli, 1000)
                unit[day] = unit.get(day, Fraction(0)) + amount
                label, was = unit_items.get("unit:" + row["category_id"], (f"Electricity: {row['name']}", Fraction(0)))
                unit_items["unit:" + row["category_id"]] = (label, was + amount)

    rows, items = [], OrderedDict()
    for n in range((end - start).days + 1):
        d = start + timedelta(days=n)
        sheet, dim = sheets[f"{d.year:04d}-{d.month:02d}"], calendar.monthrange(d.year, d.month)[1]
        fixed = 0
        parts = [(k, FIXED_LABELS[k], sheet[k]) for k in FIXED] + [("custom:" + r["name"].lower(), r["name"], r["amount_paise"]) for r in sheet["custom"]]
        for key, label, monthly in parts:
            share = _round(Fraction(monthly * d.day, dim)) - _round(Fraction(monthly * (d.day - 1), dim))   # cumulative rounding: the month adds up exactly
            fixed += share
            if share:
                items[key] = (label, items.get(key, (label, 0))[1] + share)
        u = _round(unit.get(d, Fraction(0)))
        rows.append({"date": d.isoformat(), "fixed_paise": fixed, "unit_paise": u, "total_paise": fixed + u, "sales_paise": sales.get(d, 0)})
    for key, (label, amount) in unit_items.items():
        items[key] = (label, _round(amount))
    rows.reverse()
    total = sum(r["total_paise"] for r in rows)
    return {"from": start.isoformat(), "to": end.isoformat(), "rows": rows,
            "totals": {"total_paise": total, "fixed_paise": sum(r["fixed_paise"] for r in rows), "unit_paise": sum(r["unit_paise"] for r in rows), "sales_paise": sum(r["sales_paise"] for r in rows),
                       "items": [{"label": l, "amount_paise": a} for l, a in items.values() if a]}}
