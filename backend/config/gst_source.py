"""The GST module's view of the shop: bills, credit notes and the shop's own details, as plain dictionaries. The GST module never imports
the sales, returns or store modules; this file is the only place that knows both sides."""
import datetime as dt

from django.utils import timezone


def _bounds(start: dt.date, end: dt.date):
    tz = timezone.get_current_timezone()
    a = timezone.make_aware(dt.datetime.combine(start, dt.time.min), tz)
    b = timezone.make_aware(dt.datetime.combine(end + dt.timedelta(days=1), dt.time.min), tz)
    return a, b


def _line(ln) -> dict:
    return {"name": ln.name, "hsn": ln.hsn, "unit": ln.unit, "qty_milli": ln.qty_milli, "rate_bp": ln.tax_bp,
            "taxable_paise": ln.total_paise - ln.tax_paise, "tax_paise": ln.tax_paise}


def _day(value) -> str:
    return timezone.localtime(value).date().isoformat()


def shop() -> dict:
    from dsp_store.django_app.service import profile_dict
    p = profile_dict()
    return {"name": p["name"], "gstin": p["gstin"], "state_code": p["state_code"], "email": p.get("email", "")}


def invoices(start: dt.date, end: dt.date) -> list[dict]:
    from dsp_sales.django_app.models import Invoice
    a, b = _bounds(start, end)
    out = []
    for inv in Invoice.objects.filter(status="active", created_at__gte=a, created_at__lt=b).prefetch_related("lines").order_by("seq"):
        out.append({"number": inv.number, "date": _day(inv.created_at), "total_paise": inv.total_paise, "gstin": inv.customer_gstin,
                    "pos": inv.place_of_supply or (inv.shop or {}).get("state_code", ""), "name": inv.customer_name, "lines": [_line(l) for l in inv.lines.all()]})
    return out


def notes(start: dt.date, end: dt.date) -> list[dict]:
    from dsp_returns.django_app.models import SalesReturn
    from dsp_sales.django_app.models import Invoice
    a, b = _bounds(start, end)
    rows = list(SalesReturn.objects.filter(created_at__gte=a, created_at__lt=b).prefetch_related("lines").order_by("seq"))
    origin = {i.id: i for i in Invoice.objects.filter(id__in=[r.invoice_id for r in rows])}
    out = []
    for r in rows:
        inv = origin.get(r.invoice_id)
        out.append({"number": r.number, "date": _day(r.created_at), "total_paise": r.total_paise, "invoice_number": r.invoice_number,
                    "invoice_date": _day(inv.created_at) if inv else "", "gstin": inv.customer_gstin if inv else "", "name": r.customer_name,
                    "pos": (inv.place_of_supply or (inv.shop or {}).get("state_code", "")) if inv else "", "orig_total_paise": inv.total_paise if inv else 0,
                    "lines": [_line(l) for l in r.lines.all()]})
    return out


def purchases(start: dt.date, end: dt.date) -> list[dict]:
    """Purchases bought from suppliers in the period (not cancelled, not the shop's own production), with the GST recorded on each line."""
    from dsp_purchases.django_app.models import Purchase
    out = []
    for p in Purchase.objects.filter(kind="purchase", status="active", date__gte=start, date__lte=end).prefetch_related("lines").order_by("date", "created_at"):
        out.append({"number": p.number, "bill_no": p.bill_no, "date": p.date.isoformat(), "name": p.supplier_name, "gstin": p.supplier_gstin, "pos": p.supply_state, "total_paise": p.total_paise,
                    "lines": [{"name": l.name, "hsn": l.hsn, "rate_bp": l.tax_bp, "taxable_paise": l.total_paise - l.tax_paise, "tax_paise": l.tax_paise} for l in p.lines.all()]})
    return out


def documents(start: dt.date, end: dt.date) -> list[dict]:
    """Every bill (cancelled ones too, marked) and credit note of the period, with all that is printed on it, for the CA's zip."""
    from dsp_returns.django_app.models import SalesReturn
    from dsp_sales.django_app.models import Invoice
    a, b = _bounds(start, end)
    place = lambda shop: ", ".join(x for x in (shop.get("place"),) if x)
    row = lambda l: {"name": l.name, "hsn": l.hsn, "unit": l.unit, "qty_milli": l.qty_milli, "price_paise": l.price_paise, "rate_bp": l.tax_bp, "total_paise": l.total_paise}
    out = []
    for inv in Invoice.objects.filter(created_at__gte=a, created_at__lt=b).prefetch_related("lines").order_by("seq"):
        s = inv.shop or {}
        out.append({"kind": "invoice", "number": inv.number, "date": _day(inv.created_at), "time": timezone.localtime(inv.created_at).strftime("%H:%M"), "status": inv.status,
                    "shop": {"name": s.get("name", ""), "address": s.get("address", ""), "place": place(s), "phone": s.get("phone", ""), "gstin": s.get("gstin", "")},
                    "customer": {"name": inv.customer_name, "phone": inv.customer_phone, "gstin": inv.customer_gstin}, "pos": inv.place_of_supply or s.get("state_code", ""),
                    "lines": [row(l) for l in inv.lines.all()], "subtotal_paise": inv.subtotal_paise, "discount_paise": inv.discount_paise, "tax_paise": inv.tax_paise,
                    "total_paise": inv.total_paise, "pay": inv.pay_method})
    rows = list(SalesReturn.objects.filter(created_at__gte=a, created_at__lt=b).prefetch_related("lines").order_by("seq"))
    origin = {i.id: i for i in Invoice.objects.filter(id__in=[r.invoice_id for r in rows])}
    for r in rows:
        inv = origin.get(r.invoice_id)
        s = (inv.shop if inv else None) or r.shop or {}
        out.append({"kind": "note", "number": r.number, "date": _day(r.created_at), "time": timezone.localtime(r.created_at).strftime("%H:%M"), "status": "active",
                    "invoice_number": r.invoice_number, "reason": r.reason,
                    "shop": {"name": s.get("name", ""), "address": s.get("address", ""), "place": place(s), "phone": s.get("phone", ""), "gstin": s.get("gstin", "")},
                    "customer": {"name": r.customer_name, "phone": r.customer_phone, "gstin": inv.customer_gstin if inv else ""},
                    "pos": (inv.place_of_supply or s.get("state_code", "")) if inv else "", "lines": [row(l) for l in r.lines.all()], "subtotal_paise": r.subtotal_paise,
                    "discount_paise": r.discount_paise, "tax_paise": r.tax_paise, "total_paise": r.total_paise, "pay": r.refund_method})
    return out
