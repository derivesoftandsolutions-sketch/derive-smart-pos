"""What came back in a period (credit notes), for the ledger. Reads the returns module only when the shop has it."""
from django.apps import apps
from django.db.models import Count, Sum


def installed() -> bool:
    return apps.is_installed("dsp_returns.django_app")


def period_returns(start, end, *, cashier_id: str = "", with_profit: bool = False) -> dict | None:
    """Count and money of the credit notes dated start..end. None when the module is not installed. profit_paise is the profit those returns took away."""
    if not installed():
        return None
    from dsp_returns.django_app.models import ReturnLine, SalesReturn
    rows = SalesReturn.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
    if cashier_id:
        rows = rows.filter(actor_id=cashier_id)
    agg = rows.aggregate(n=Count("id"), total=Sum("total_paise"), tax=Sum("tax_paise"), refund=Sum("refund_paise"), dues=Sum("dues_paise"))
    out = {"count": agg["n"] or 0, "total_paise": agg["total"] or 0, "tax_paise": agg["tax"] or 0, "refund_paise": agg["refund"] or 0, "dues_paise": agg["dues"] or 0}
    if with_profit:
        lost = 0
        for l in ReturnLine.objects.filter(ret__in=rows):
            revenue = l.gross_paise - l.discount_paise - (l.tax_paise if l.tax_inclusive else 0)
            back = (2 * l.cost_paise * l.qty_milli + 1000) // 2000 if l.restocked and l.cost_paise is not None else 0     # goods that went back on the shelf are not a loss
            lost += revenue - back
        out["profit_paise"] = lost
    return out
