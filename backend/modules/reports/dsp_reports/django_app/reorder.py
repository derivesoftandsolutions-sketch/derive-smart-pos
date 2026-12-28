"""What to buy next: every low item with a suggested quantity, grouped by the supplier it was last bought from. Reads stock, purchases and sales; changes nothing."""
from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from dsp_catalog.core import is_low
from dsp_catalog.django_app.models import Product
from dsp_catalog.django_app.service import get_settings
from dsp_purchases.django_app.models import PurchaseLine
from dsp_sales.django_app.models import Invoice, InvoiceLine

NO_SUPPLIER = "No supplier yet"
SALES_DAYS = 30


def _ceil_unit(milli: int) -> int:
    """Round up to a whole unit (1000 milli), so the list never asks for half a bottle."""
    return -(-milli // 1000) * 1000


def reorder(*, with_cost: bool = False) -> dict:
    level = get_settings()["low_stock_default"] * 1000
    low = [p for p in Product.objects.filter(is_active=True, track_stock=True).order_by("name")
           if is_low(p.track_stock, p.stock_milli, p.reorder_milli, level)]
    ids = [p.id for p in low]
    last: dict = {}                                     # product id -> (supplier name, cost, supplier id) from its newest active purchase
    for ln in PurchaseLine.objects.filter(product_id__in=ids, purchase__status="active", purchase__kind="purchase").select_related("purchase").order_by("purchase__date", "purchase__created_at"):
        last[ln.product_id] = (ln.purchase.supplier_name or NO_SUPPLIER, ln.cost_paise, str(ln.purchase.supplier_id) if ln.purchase.supplier_id else "")
    since = timezone.now() - timedelta(days=SALES_DAYS)
    sold = dict(InvoiceLine.objects.filter(product_id__in=ids, invoice__status="active", invoice__created_at__gte=since).values_list("product_id").annotate(q=Sum("qty_milli")))
    groups: dict[str, dict] = {}
    for p in low:
        target = (p.reorder_milli if p.reorder_milli is not None else level) * 2          # refill to double the alert level
        need = _ceil_unit(max(target - p.stock_milli, 1000))
        supplier, last_cost, supplier_id = last.get(p.id, (NO_SUPPLIER, None, ""))
        row = {"product_id": str(p.id), "name": p.name, "unit": p.unit, "stock_milli": p.stock_milli, "suggest_milli": need, "sold_30d_milli": int(sold.get(p.id) or 0)}
        if with_cost:
            cost = last_cost if last_cost is not None else p.cost_paise
            row["cost_paise"] = cost
            row["estimate_paise"] = round(cost * need / 1000) if cost is not None else None
        g = groups.setdefault(supplier, {"supplier": supplier, "supplier_id": supplier_id, "rows": [], "estimate_paise": 0})
        g["rows"].append(row)
        g["estimate_paise"] += row.get("estimate_paise") or 0
    out = sorted(groups.values(), key=lambda g: (g["supplier"] == NO_SUPPLIER, g["supplier"].lower()))
    return {"groups": out, "totals": {"items": len(low), "suppliers": len([g for g in out if g["supplier"] != NO_SUPPLIER]),
                                      **({"estimate_paise": sum(g["estimate_paise"] for g in out)} if with_cost else {})}}


def csv_lines(d: dict) -> list[list[str]]:
    def qty(m): return f"{m / 1000:g}"
    head = ["Supplier", "Item", "Unit", "In stock", "Sold in 30 days", "Suggested to buy"]
    with_cost = "estimate_paise" in d["totals"]
    lines = [head + (["Last cost", "Estimate"] if with_cost else [])]
    for g in d["groups"]:
        for r in g["rows"]:
            row = [g["supplier"], r["name"], r["unit"], qty(r["stock_milli"]), qty(r["sold_30d_milli"]), qty(r["suggest_milli"])]
            if with_cost:
                row += [f"{r['cost_paise'] / 100:.2f}" if r.get("cost_paise") is not None else "", f"{r['estimate_paise'] / 100:.2f}" if r.get("estimate_paise") is not None else ""]
            lines.append(row)
    return lines
