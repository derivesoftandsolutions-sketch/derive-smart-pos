"""The numbers for the dashboard: today's sales, profit, payment split, a week of sales, best sellers."""
from collections import defaultdict
from datetime import timedelta

from django.db.models import F, Count, Sum
from django.utils import timezone

from .models import Invoice, InvoiceLine
from .service import _profit, invoice_dict

WEEK = 7


def summary(*, cashier_id: str = "", with_profit: bool = False) -> dict:
    today = timezone.localdate()
    start = today - timedelta(days=WEEK - 1)
    base = Invoice.objects.filter(created_at__date__gte=start)
    if cashier_id:
        base = base.filter(cashier_id=cashier_id)
    active = base.filter(status="active")

    per_day = {d: 0 for d in ((start + timedelta(days=i)) for i in range(WEEK))}
    for row in active.values("created_at__date").annotate(t=Sum("total_paise")):
        per_day[row["created_at__date"]] = row["t"]

    day = active.filter(created_at__date=today)
    totals = day.aggregate(total=Sum("total_paise"), bills=Count("id"), tax=Sum("tax_paise"), discount=Sum("discount_paise"))
    by_pay = {m: 0 for m in ("cash", "upi", "card", "credit", "wallet", "giftcard")}
    for row in day.values("pay_method").annotate(t=Sum(F("total_paise") - F("wallet_paise") - F("gift_paise"))):     # a bill paid in parts counts each part under its own kind
        by_pay[row["pay_method"]] += row["t"] or 0
    pre = day.aggregate(w=Sum("wallet_paise"), g=Sum("gift_paise"))
    by_pay["wallet"] += pre["w"] or 0
    by_pay["giftcard"] += pre["g"] or 0

    top = defaultdict(lambda: [0, 0])
    for row in InvoiceLine.objects.filter(invoice__in=day).values("name").annotate(q=Sum("qty_milli"), t=Sum("total_paise")):
        top[row["name"]] = [row["q"], row["t"]]
    best = [{"name": n, "qty_milli": q, "total_paise": t} for n, (q, t) in sorted(top.items(), key=lambda kv: -kv[1][1])[:5]]

    out = {
        "today": {"date": today.isoformat(), "total_paise": totals["total"] or 0, "bills": totals["bills"] or 0, "tax_paise": totals["tax"] or 0,
                  "discount_paise": totals["discount"] or 0, "cancelled": base.filter(status="cancelled", created_at__date=today).count(), "by_pay": by_pay},
        "week": [{"date": d.isoformat(), "total_paise": t} for d, t in sorted(per_day.items())],
        "best_sellers": best,
        "recent": [invoice_dict(i, lines=False) for i in base.order_by("-seq")[:5]],
    }
    if with_profit:
        profit, unknown = 0, 0
        for inv in day.prefetch_related("lines"):
            p, u = _profit(inv)
            profit, unknown = profit + p, unknown + u
        out["today"]["profit_paise"], out["today"]["profit_unknown_lines"] = profit, unknown
    return out
