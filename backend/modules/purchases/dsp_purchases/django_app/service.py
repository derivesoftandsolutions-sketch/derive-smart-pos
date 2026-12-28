"""Suppliers and purchases. `post_entry` is the only place a supplier balance changes; a purchase adds stock through the catalog."""
import datetime
import re
import uuid

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from dsp_catalog.core import RuleError as CatalogRuleError, format_qty, parse_qty
from dsp_catalog.django_app import conf as catalog_conf, service as catalog
from dsp_catalog.django_app.models import Product

from ..core import (MAX_LINES, RuleError, clean_gstin, clean_method, clean_name, clean_paise, clean_phone, clean_text, cost_before_gst, line_tax, line_total)
from . import conf
from .models import Counter, Purchase, PurchaseLine, Supplier, SupplierEntry


class PurchasesError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except RuleError as exc:
        raise PurchasesError(exc.code, exc.message) from None


def valid_id(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


def _rupees(paise: int) -> str:
    return f"₹{paise // 100:,}.{paise % 100:02d}"


# ---- suppliers ----
def supplier_dict(s: Supplier) -> dict:
    return {"id": str(s.id), "name": s.name, "phone": s.phone, "address": s.address, "gstin": s.gstin, "note": s.note,
            "balance_paise": s.balance_paise, "is_active": s.is_active, "created_at": s.created_at.isoformat()}


def entry_dict(e: SupplierEntry) -> dict:
    return {"id": e.id, "kind": e.kind, "amount_paise": e.amount_paise, "method": e.method, "purchase_id": str(e.purchase_id) if e.purchase_id else None,
            "ref": e.ref, "note": e.note, "by": e.by, "at": e.at.isoformat()}


def get_supplier(pk) -> Supplier | None:
    return Supplier.objects.filter(pk=pk).first() if valid_id(pk) else None


def list_suppliers(*, q: str = "", due: bool = False, active: str = "1", limit: int = 50, offset: int = 0):
    """(suppliers, how many match, total the shop owes to everybody)."""
    qs = Supplier.objects.all()
    if active == "1":
        qs = qs.filter(is_active=True)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q))
    if due:
        qs = qs.filter(balance_paise__gt=0).order_by("-balance_paise", "name")
    owed = Supplier.objects.filter(balance_paise__gt=0).aggregate(t=Sum("balance_paise"))["t"] or 0
    return list(qs[offset:offset + limit]), qs.count(), owed


def _same_phone(phone: str, exclude=None) -> bool:
    return bool(phone) and Supplier.objects.filter(phone=phone).exclude(pk=getattr(exclude, "pk", None)).exists()


def _supplier_fields(data: dict, current: Supplier | None) -> dict:
    out: dict = {}
    if current is None or "name" in data:
        out["name"] = _wrap(clean_name, data.get("name"))
    if "phone" in data:
        out["phone"] = _wrap(clean_phone, data.get("phone"))
    if "address" in data:
        out["address"] = _wrap(clean_text, data.get("address"), 200, "The address")
    if "gstin" in data:
        out["gstin"] = _wrap(clean_gstin, data.get("gstin"))
    if "note" in data:
        out["note"] = _wrap(clean_text, data.get("note"), 200, "The note")
    if current is not None and "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise PurchasesError("BAD_VALUE", "Show or hide: true or false.")
        out["is_active"] = data["is_active"]
    if out.get("phone") and _same_phone(out["phone"], current):
        raise PurchasesError("PHONE_TAKEN", "Another supplier already has this mobile number.", 409)
    return out


def create_supplier(actor, data: dict, ip: str = "") -> Supplier:
    s = Supplier.objects.create(**_supplier_fields(data, None))
    conf.audit("supplier.created", actor=actor, target_type="supplier", target_id=s.id, detail={"name": s.name}, ip=ip)
    return s


def update_supplier(actor, s: Supplier, data: dict, ip: str = "") -> Supplier:
    fields = _supplier_fields(data, s)
    changes = {k: v for k, v in fields.items() if getattr(s, k) != v}
    for k, v in changes.items():
        setattr(s, k, v)
    if changes:
        s.save(update_fields=list(changes))
        conf.audit("supplier.updated", actor=actor, target_type="supplier", target_id=s.id, detail={"changes": changes}, ip=ip)
    return s


def post_entry(supplier_id, kind: str, amount_paise: int, *, actor=None, method: str = "", purchase_id=None, ref: str = "", note: str = "") -> SupplierEntry:
    with transaction.atomic():
        s = Supplier.objects.select_for_update().get(pk=supplier_id)
        e = SupplierEntry.objects.create(supplier=s, kind=kind, amount_paise=amount_paise, method=method, purchase_id=purchase_id, ref=ref[:40],
                                         note=note[:200], by=getattr(actor, "email", "") or "")
        s.balance_paise += amount_paise
        s.save(update_fields=["balance_paise"])
    return e


def statement(s: Supplier, limit: int = 100) -> list[SupplierEntry]:
    return list(s.entries.all()[:limit])


def pay_supplier(actor, s: Supplier, data: dict, ip: str = "") -> SupplierEntry:
    amount = _wrap(clean_paise, data.get("amount_paise"), "Amount paid", allow_zero=False)
    method = _wrap(clean_method, data.get("method"))
    note = _wrap(clean_text, data.get("note"), 200, "The note")
    e = post_entry(s.pk, "payment", -amount, actor=actor, method=method, note=note)
    conf.audit("supplier.payment", actor=actor, target_type="supplier", target_id=s.id, detail={"amount_paise": amount, "method": method}, ip=ip)
    return e


def adjust_supplier(actor, s: Supplier, data: dict, ip: str = "") -> SupplierEntry:
    amount = _wrap(clean_paise, data.get("amount_paise"), "Amount", allow_zero=False, signed=True)
    note = _wrap(clean_text, data.get("note"), 200, "The reason")
    if len(note) < 3:
        raise PurchasesError("BAD_REASON", "Write the reason for this correction (at least 3 letters).")
    e = post_entry(s.pk, "adjust", amount, actor=actor, note=note)
    conf.audit("supplier.adjusted", actor=actor, target_type="supplier", target_id=s.id, detail={"amount_paise": amount, "note": note}, ip=ip)
    return e


# ---- purchases ----
def purchase_dict(p: Purchase, with_lines: bool = True) -> dict:
    out = {"id": str(p.id), "number": p.number, "kind": p.kind, "supplier_id": str(p.supplier_id) if p.supplier_id else None, "supplier_name": p.supplier_name,
           "bill_no": p.bill_no, "supplier_gstin": p.supplier_gstin, "date": p.date.isoformat(), "total_paise": p.total_paise, "paid_paise": p.paid_paise, "due_paise": 0 if p.kind == "production" else p.total_paise - p.paid_paise,
           "method": p.method, "note": p.note, "status": p.status, "cancel_reason": p.cancel_reason, "created_by": p.created_by,
           "created_at": p.created_at.isoformat()}
    if with_lines:
        out["tax_paise"] = sum(l.tax_paise for l in p.lines.all())
        out["lines"] = [{"product_id": str(l.product_id), "name": l.name, "unit": l.unit, "qty": format_qty(l.qty_milli), "cost_paise": l.cost_paise,
                         "hsn": l.hsn, "tax_bp": l.tax_bp, "tax_inclusive": l.tax_inclusive, "tax_paise": l.tax_paise, "total_paise": l.total_paise} for l in p.lines.all()]
    return out


def get_purchase(pk) -> Purchase | None:
    return Purchase.objects.prefetch_related("lines").filter(pk=pk).first() if valid_id(pk) else None


def list_purchases(*, q: str = "", supplier: str = "", kind: str = "", start=None, end=None, limit: int = 50, offset: int = 0):
    qs = Purchase.objects.all()
    if kind in ("purchase", "production"):
        qs = qs.filter(kind=kind)
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(bill_no__icontains=q) | Q(supplier_name__icontains=q))
    if supplier and valid_id(supplier):
        qs = qs.filter(supplier_id=supplier)
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)
    return list(qs[offset:offset + limit]), qs.count()


def _next_number(kind: str) -> str:
    c, _ = Counter.objects.select_for_update().get_or_create(key=kind)
    c.value += 1
    c.save(update_fields=["value"])
    return f"{'PRD' if kind == 'production' else 'PUR'}-{c.value:04d}"


def _clean_date(value) -> datetime.date:
    today = timezone.localdate()
    if value in (None, ""):
        return today
    try:
        d = datetime.date.fromisoformat(str(value))
    except ValueError:
        raise PurchasesError("BAD_DATE", "Write the purchase date like 2026-11-24.") from None
    if d > today:
        raise PurchasesError("BAD_DATE", "The purchase date cannot be in the future.")
    return d


def _clean_lines(raw) -> list[tuple[Product, int, int, str, int]]:
    if not isinstance(raw, list) or not raw:
        raise PurchasesError("EMPTY", "Add at least one product.")
    if len(raw) > MAX_LINES:
        raise PurchasesError("TOO_MANY_LINES", f"A purchase can have at most {MAX_LINES} lines.")
    units = catalog_conf.units(include_hidden=True)
    out = []
    for item in raw:
        pid = item.get("product_id") if isinstance(item, dict) else None
        p = Product.objects.filter(pk=pid).first() if catalog.valid_id(pid) else None
        if p is None:
            raise PurchasesError("BAD_PRODUCT", "A product on the purchase does not exist.")
        if not p.is_active:
            raise PurchasesError("PRODUCT_HIDDEN", f"{p.name} is hidden. Show it again to buy it.")
        try:
            qty = parse_qty(item.get("qty"), p.unit, units)
            cost = catalog.parse_rupees(item.get("cost"))
        except CatalogRuleError as exc:
            raise PurchasesError("BAD_LINE", f"{p.name}: {exc}") from None
        if qty <= 0:
            raise PurchasesError("BAD_QTY", f"{p.name}: the quantity must be more than zero.")
        if cost <= 0 or cost > 1_000_000_000:
            raise PurchasesError("BAD_COST", f"{p.name}: type the cost per {p.unit}.")
        bp = item.get("tax_bp", 0)
        if bp in (None, ""):
            bp = 0
        if isinstance(bp, bool) or not isinstance(bp, int) or not 0 <= bp <= 4000:
            raise PurchasesError("BAD_TAX", f"{p.name}: the GST rate is a number from 0 to 40.")
        hsn = re.sub(r"\s", "", str(item.get("hsn") or p.hsn or ""))
        if hsn and not re.fullmatch(r"\d{4,8}", hsn):
            raise PurchasesError("BAD_HSN", f"{p.name}: an HSN code has 4 to 8 digits.")
        out.append((p, qty, cost, hsn, bp))
    return out


def create_purchase(actor, data: dict, ip: str = "", kind: str = "purchase") -> Purchase:
    """kind=production: the shop made these goods itself (a manufacturer). No supplier and no payment; the cost is the production cost."""
    making = kind == "production"
    lines = _clean_lines(data.get("lines"))
    day = _clean_date(data.get("date"))
    bill_no = _wrap(clean_text, data.get("bill_no"), 40, "The supplier's bill number")
    note = _wrap(clean_text, data.get("note"), 200, "The note")
    update_cost = data.get("update_cost", True)
    if not isinstance(update_cost, bool):
        raise PurchasesError("BAD_VALUE", "Update cost price: true or false.")
    incl = data.get("cost_includes_gst", True)
    if not isinstance(incl, bool):
        raise PurchasesError("BAD_VALUE", "Cost includes GST: true or false.")
    lines = [(pr, q, c, h, 0 if making else bp) for pr, q, c, h, bp in lines]       # goods the shop made itself carry no input GST
    taxes = [line_tax(line_total(q, c), bp, incl) for _, q, c, _, bp in lines]
    totals = [t for _, t in taxes]
    total = sum(totals)
    if total > 1_000_000_000:
        raise PurchasesError("TOO_BIG", "This purchase is too large.")
    try:
        paid = catalog.parse_rupees(data["paid"]) if not making and data.get("paid") not in (None, "") else 0
    except CatalogRuleError as exc:
        raise PurchasesError("BAD_AMOUNT", f"Amount paid: {exc}") from None
    if paid > total:
        raise PurchasesError("OVERPAID", f"You cannot pay more than the purchase total of {_rupees(total)}.")
    method = _wrap(clean_method, data.get("method")) if paid else ""
    supplier = None
    if not making and data.get("supplier_id") not in (None, ""):
        supplier = get_supplier(data["supplier_id"])
        if supplier is None:
            raise PurchasesError("BAD_SUPPLIER", "That supplier does not exist.")
        if not supplier.is_active:
            raise PurchasesError("SUPPLIER_HIDDEN", f"{supplier.name} is hidden. Show the supplier again to buy.")
    if not making and total - paid > 0 and supplier is None:
        raise PurchasesError("NEED_SUPPLIER", "Choose the supplier for the part you have not paid, or pay the full amount.")
    with transaction.atomic():
        number = _next_number(kind)
        p = Purchase.objects.create(number=number, kind=kind, supplier=supplier, supplier_name=supplier.name if supplier else "", bill_no=bill_no, date=day,
                                    supplier_gstin=supplier.gstin if supplier else "", supply_state=supplier.gstin[:2] if supplier and supplier.gstin else "",
                                    total_paise=total, paid_paise=paid, method=method, note=note, created_by=getattr(actor, "email", "") or "")
        for (prod, qty, cost, hsn, bp), (tax, t) in zip(lines, taxes):
            PurchaseLine.objects.create(purchase=p, product_id=prod.pk, name=prod.name, unit=prod.unit, qty_milli=qty, cost_paise=cost, hsn=hsn, tax_bp=bp,
                                        tax_inclusive=incl, tax_paise=tax, total_paise=t)
            if prod.track_stock:
                try:
                    catalog.adjust_stock(actor, prod, format_qty(qty), kind, f"{number} {supplier.name if supplier else ''}".strip(), ip)
                except catalog.CatalogError as exc:
                    raise PurchasesError(exc.code, f"{prod.name}: {exc.message}", exc.status) from None
            new_cost = cost_before_gst(cost, bp, incl)                # profit is worked out before GST, and GST paid on purchases is claimed back
            if update_cost and prod.cost_paise != new_cost:
                Product.objects.filter(pk=prod.pk).update(cost_paise=new_cost)
                conf.audit("product.cost_from_purchase", actor=actor, target_type="product", target_id=prod.pk,
                           detail={"name": prod.name, "from": prod.cost_paise, "to": new_cost, "purchase": number}, ip=ip)
        if supplier:
            post_entry(supplier.pk, "purchase", total, actor=actor, purchase_id=p.id, ref=number, note=bill_no)
            if paid:
                post_entry(supplier.pk, "payment", -paid, actor=actor, method=method, purchase_id=p.id, ref=number, note="Paid with the purchase")
    conf.audit("production.created" if making else "purchase.created", actor=actor, target_type="purchase", target_id=p.id, detail={"number": number, "total_paise": total, "paid_paise": paid}, ip=ip)
    return p


def cancel_purchase(actor, p: Purchase, reason, ip: str = "") -> Purchase:
    """Takes the stock back out and reverses the supplier's account. What was already paid stays as the supplier's credit."""
    reason = _wrap(clean_text, reason, 200, "The reason")
    if len(reason) < 3:
        raise PurchasesError("BAD_REASON", "Write why this purchase is cancelled (at least 3 letters).")
    with transaction.atomic():
        p = Purchase.objects.select_for_update().get(pk=p.pk)
        if p.status != "active":
            raise PurchasesError("ALREADY_CANCELLED", "This purchase is already cancelled.", 409)
        for l in p.lines.all():
            prod = Product.objects.filter(pk=l.product_id).first()
            if prod is not None and prod.track_stock:
                try:
                    catalog.adjust_stock(actor, prod, f"-{format_qty(l.qty_milli)}", p.kind, f"{p.number} cancelled", ip)
                except catalog.CatalogError as exc:
                    raise PurchasesError(exc.code, f"{prod.name}: {exc.message} Stock from this purchase has already been sold.", exc.status) from None
        if p.supplier_id:
            post_entry(p.supplier_id, "purchase_cancel", -p.total_paise, actor=actor, purchase_id=p.id, ref=p.number, note=reason)
        p.status, p.cancelled_at, p.cancel_reason = "cancelled", timezone.now(), reason
        p.save(update_fields=["status", "cancelled_at", "cancel_reason"])
    conf.audit("purchase.cancelled", actor=actor, target_type="purchase", target_id=p.id, detail={"number": p.number, "reason": reason}, ip=ip)
    return p
