"""The day-end sheet: one day's sales by payment type, returns, expenses and every cash-drawer shift with its shortage or extra.
Reads the ledger, the returns and the shifts the other modules keep; changes nothing."""
from datetime import date

from django.apps import apps
from django.utils import timezone

from . import service


def _day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return timezone.localdate()


def _shifts(day: date) -> dict | None:
    """Shifts that were opened on this day, with what each drawer should have held and what was counted. None when the shifts module is not installed."""
    if not apps.is_installed("dsp_shifts.django_app"):
        return None
    from dsp_shifts.django_app import service as shifts
    from dsp_shifts.django_app.models import Shift
    rows = []
    for s in Shift.objects.filter(opened_at__date=day).order_by("opened_at"):
        d = shifts.shift_dict(s, detail=False)
        d["close_note"] = s.close_note
        rows.append(d)
    closed = [r for r in rows if r["status"] == "closed"]
    return {"rows": rows, "open": len(rows) - len(closed), "short_paise": sum(-r["difference_paise"] for r in closed if r["difference_paise"] < 0),
            "extra_paise": sum(r["difference_paise"] for r in closed if r["difference_paise"] > 0), "expected_paise": sum(r["expected_paise"] for r in closed),
            "counted_paise": sum(r["counted_paise"] for r in closed)}


def day_end(day_text: str = "", *, with_profit: bool = False) -> dict:
    day = _day(day_text)
    led = service.ledger(day_from=day.isoformat(), day_to=day.isoformat(), group="payment", cashier_id="", with_profit=with_profit)
    t = led["totals"]
    out = {"date": day.isoformat(), "bills": t["bills"], "cancelled": t["cancelled"], "sales_paise": t["total_paise"], "discount_paise": t["discount_paise"],
           "tax_paise": t["tax_paise"], "by_pay": led["by_pay"], "returns": led.get("returns"), "net_sales_paise": t.get("net_total_paise", t["total_paise"]),
           "shifts": _shifts(day)}
    if with_profit:
        out["profit_paise"] = t.get("net_profit_paise")
        out["expenses_paise"] = led.get("expenses", {}).get("total_paise")
    return out


def csv_lines(d: dict) -> list[list[str]]:
    def rs(p) -> str:
        return f"{(p or 0) / 100:.2f}"
    lines = [["Day end", d["date"]], [], ["Bills", d["bills"]], ["Cancelled bills", d["cancelled"]], ["Sales", rs(d["sales_paise"])], ["GST in sales", rs(d["tax_paise"])]]
    lines += [[f"Paid by {k}", rs(v)] for k, v in d["by_pay"].items()]
    if d.get("returns") and d["returns"]["count"]:
        lines += [["Returns (credit notes)", d["returns"]["count"]], ["Returned value", rs(d["returns"]["total_paise"])], ["Sales after returns", rs(d["net_sales_paise"])]]
    if "profit_paise" in d:
        lines += [["Expenses", rs(d.get("expenses_paise"))], ["Profit after expenses", rs(d["profit_paise"])]]
    sh = d.get("shifts")
    if sh:
        lines += [[], ["Shifts"], ["Person", "Opened", "Closed", "Float", "Should be", "Counted", "Difference", "Note"]]
        for r in sh["rows"]:
            lines.append([r["user_name"], r["opened_at"], r["closed_at"] or "open", rs(r["opening_paise"]), rs(r["expected_paise"]) if r["expected_paise"] is not None else "",
                          rs(r["counted_paise"]) if r["counted_paise"] is not None else "", rs(r["difference_paise"]) if r["difference_paise"] is not None else "", r["close_note"]])
    return [[str(c) for c in line] for line in lines]
