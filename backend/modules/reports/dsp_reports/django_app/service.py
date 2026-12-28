"""The ledger: sales and profit per day or per product over a period. Cancelled bills are never counted."""
from django.db.models import Count, F, Sum
from django.utils import timezone

from dsp_sales.django_app.models import Invoice, InvoiceLine
from dsp_sales.django_app.service import line_profit, round_half

from ..core import PAY_NAMES, parse_period
from . import conf
from .costs import period_costs, period_targets
from .returns import period_returns


def _new() -> dict:
    return {"total_paise": 0, "profit_paise": 0, "unknown_lines": 0, "sales_paise": 0, "cost_paise": 0}


def _add_profit(row: dict, line: InvoiceLine) -> None:
    p = line_profit(line)
    if p is None:
        row["unknown_lines"] += 1
    else:
        cost = round_half(line.cost_paise * line.qty_milli, 1000)
        row["profit_paise"] += p
        row["cost_paise"] += cost                 # what the goods cost (purchase price or production cost)
        row["sales_paise"] += p + cost            # what they sold for, before GST; only lines with a known cost, so profit = sales - cost


def _by_person(base, active, group: str, with_profit: bool) -> list[dict]:
    """One row per cashier (or per billing counter): bills, cancelled, discount, GST, what came in by each payment kind, and profit."""
    idf, namef, none_name = (("cashier_id", "cashier_name", "Unknown") if group == "cashier" else ("counter_id", "counter_name", "No counter (owner's PC or older bills)"))

    def blank(key, name):
        return {idf: key, "name": name or none_name, "bills": 0, "cancelled": 0, "discount_paise": 0, "tax_paise": 0, "total_paise": 0,
                "cash_paise": 0, "upi_paise": 0, "card_paise": 0, "credit_paise": 0, "wallet_paise": 0, "giftcard_paise": 0, **_new()}
    rows: dict = {}
    for r in active.values(idf, namef, "pay_method").annotate(n=Count("id"), disc=Sum("discount_paise"), tax=Sum("tax_paise"), total=Sum("total_paise"),
                                                            wal=Sum("wallet_paise"), gift=Sum("gift_paise")):
        row = rows.setdefault(r[idf], blank(r[idf], r[namef]))
        row["bills"] += r["n"]; row["discount_paise"] += r["disc"] or 0; row["tax_paise"] += r["tax"] or 0; row["total_paise"] += r["total"] or 0
        wal, gift = r["wal"] or 0, r["gift"] or 0                  # a bill paid in parts: each part under its own kind, the rest under the bill's method
        row[r["pay_method"] + "_paise"] += (r["total"] or 0) - wal - gift
        row["wallet_paise"] += wal; row["giftcard_paise"] += gift
    for r in base.filter(status="cancelled").values(idf, namef).annotate(n=Count("id")):
        rows.setdefault(r[idf], blank(r[idf], r[namef]))["cancelled"] += r["n"]
    if with_profit:
        for line in InvoiceLine.objects.filter(invoice__in=active).select_related("invoice"):
            _add_profit(rows[getattr(line.invoice, idf)], line)
    return sorted(rows.values(), key=lambda r: -r["total_paise"])


def ledger(*, day_from: str = "", day_to: str = "", group: str = "day", cashier_id: str = "", with_profit: bool = False) -> dict:
    start, end = parse_period(day_from, day_to, timezone.localdate())
    base = Invoice.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
    if cashier_id:
        base = base.filter(cashier_id=cashier_id)
    active = base.filter(status="active")
    cancelled = {r["created_at__date"]: r["n"] for r in base.filter(status="cancelled").values("created_at__date").annotate(n=Count("id"))}

    if group == "product":
        rows: dict[tuple, dict] = {}
        for line in InvoiceLine.objects.filter(invoice__in=active):
            row = rows.setdefault((line.code, line.name), {"name": line.name, "code": line.code, "qty_milli": 0, **_new()})
            row["qty_milli"] += line.qty_milli
            row["total_paise"] += line.total_paise
            _add_profit(row, line)
        out = sorted(rows.values(), key=lambda r: -r["total_paise"])
    elif group == "payment":
        rows_by = {m: {"method": m, "name": PAY_NAMES[m], "bills": 0, "total_paise": 0, "share_bp": 0} for m in PAY_NAMES}
        for r in active.values("pay_method").annotate(n=Count("id"), total=Sum("total_paise")):
            if r["pay_method"] in rows_by:
                rows_by[r["pay_method"]].update(bills=r["n"], total_paise=r["total"] or 0)
        whole = sum(r["total_paise"] for r in rows_by.values())
        for r in rows_by.values():
            r["share_bp"] = round(r["total_paise"] * 10000 / whole) if whole else 0
        out = [r for r in rows_by.values() if r["bills"]]
        out.sort(key=lambda r: -r["total_paise"])
    elif group in ("cashier", "counter"):
        out = _by_person(base, active, group, with_profit)
    else:
        days: dict = {}
        for r in active.values("created_at__date").annotate(bills=Count("id"), disc=Sum("discount_paise"), tax=Sum("tax_paise"), total=Sum("total_paise")):
            days[r["created_at__date"]] = {"date": r["created_at__date"].isoformat(), "bills": r["bills"], "cancelled": 0, "discount_paise": r["disc"] or 0,
                                           "tax_paise": r["tax"] or 0, "total_paise": r["total"] or 0, "profit_paise": 0, "unknown_lines": 0, "sales_paise": 0, "cost_paise": 0}
        for d, n in cancelled.items():
            days.setdefault(d, {"date": d.isoformat(), "bills": 0, "cancelled": 0, "discount_paise": 0, "tax_paise": 0, "total_paise": 0, "profit_paise": 0, "unknown_lines": 0, "sales_paise": 0, "cost_paise": 0})["cancelled"] = n
        if with_profit:
            for line in InvoiceLine.objects.filter(invoice__in=active).select_related("invoice"):
                _add_profit(days[timezone.localtime(line.invoice.created_at).date()], line)
        out = [days[d] for d in sorted(days, reverse=True)]

    totals = dict.fromkeys(("total_paise", "profit_paise", "unknown_lines", "bills", "cancelled", "discount_paise", "tax_paise", "sales_paise", "cost_paise"), 0)  # all keys, even for an empty period
    for r in out:
        for k in totals:
            totals[k] += r.get(k, 0)
    if group in ("product", "cashier", "counter", "payment"):  # bills/discount/GST are per bill, not per item: take them from the bills themselves
        agg = active.aggregate(b=Count("id"), d=Sum("discount_paise"), t=Sum("tax_paise"))
        totals.update(bills=agg["b"] or 0, discount_paise=agg["d"] or 0, tax_paise=agg["t"] or 0, cancelled=sum(cancelled.values()))
    by_pay = {m: 0 for m in ("cash", "upi", "card", "credit", "wallet", "giftcard")}
    for r in active.values("pay_method").annotate(t=Sum(F("total_paise") - F("wallet_paise") - F("gift_paise"))):
        by_pay[r["pay_method"]] += r["t"] or 0
    pre = active.aggregate(w=Sum("wallet_paise"), g=Sum("gift_paise"))
    by_pay["wallet"] += pre["w"] or 0
    by_pay["giftcard"] += pre["g"] or 0
    res = {"from": start.isoformat(), "to": end.isoformat(), "group": group, "rows": out, "totals": totals, "by_pay": by_pay}
    back = period_returns(start, end, cashier_id=cashier_id, with_profit=with_profit)
    if back is not None:
        res["returns"] = back
        res["totals"]["net_total_paise"] = res["totals"]["total_paise"] - back["total_paise"]
    gone = back.get("profit_paise", 0) if back else 0       # profit the returns took away
    if with_profit and conf.feature_allowed("expenses"):
        costs = period_costs(start, end, active)
        res["expenses"] = costs
        res["totals"]["net_profit_paise"] = res["totals"]["profit_paise"] - gone - costs["total_paise"]
        res["targets"] = period_targets(start, end, res["totals"]["profit_paise"] - gone)
    if not with_profit:
        for r in res["rows"]:
            for k in ("profit_paise", "unknown_lines", "sales_paise", "cost_paise"):
                r.pop(k, None)
        for k in ("profit_paise", "unknown_lines", "sales_paise", "cost_paise"):
            res["totals"].pop(k, None)
    return res
