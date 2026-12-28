"""Returns: take items of a bill back. One transaction: stock, the credit note, the customer's account and the number succeed or fail together."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from dsp_catalog.core import RuleError as CatalogRuleError, format_qty, parse_qty
from dsp_catalog.django_app import conf as catalog_conf, service as catalog
from dsp_catalog.django_app.models import Product
from dsp_customers.django_app import service as customers
from dsp_customers.django_app.models import Customer
from dsp_sales.django_app.models import Invoice

from ..core import MAX_REASON, REFUND_METHODS, clean_reason, make_number, prepaid_back, share, split_refund
from . import conf
from .models import ReturnLine, SalesReturn, Setting

DEFAULTS = {"return_days": "30"}      # 0 = no time limit
MAX_DAYS = 3650


class ReturnsError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


# ---- settings -------------------------------------------------------------------------------------------------
def get_settings() -> dict:
    merged = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    return {"return_days": int(merged["return_days"])}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    before = get_settings()
    if "return_days" in data:
        v = data["return_days"]
        if isinstance(v, bool) or not isinstance(v, (int, str)) or not str(v).strip().isdigit() or int(v) > MAX_DAYS:
            raise ReturnsError("BAD_SETTING", f"Days to accept a return: 0 (no limit) to {MAX_DAYS}.")
        Setting.objects.update_or_create(key="return_days", defaults={"value": str(int(v))})
    after = get_settings()
    if after != before:
        conf.audit("returns.settings_changed", actor=actor, target_type="returns_settings", target_id="returns", detail={"return_days": [before["return_days"], after["return_days"]]}, ip=ip)
    return after


# ---- what can still come back ---------------------------------------------------------------------------------
def _returned_by_line(invoice_id) -> dict[int, int]:
    rows = ReturnLine.objects.filter(ret__invoice_id=invoice_id).values("invoice_line_id").annotate(q=Sum("qty_milli"))
    return {r["invoice_line_id"]: r["q"] for r in rows}


def _dues_returned(invoice_id) -> int:
    return SalesReturn.objects.filter(invoice_id=invoice_id).aggregate(s=Sum("dues_paise"))["s"] or 0


def window_open(inv: Invoice) -> bool:
    days = get_settings()["return_days"]
    return days == 0 or timezone.now() <= inv.created_at + timedelta(days=days)


def find_invoice(number: str):
    """A bill by its number (any capitalisation), for the returns screen."""
    text = (number or "").strip()[:20]
    return Invoice.objects.prefetch_related("lines").filter(number__iexact=text).first() if text else None


def returnable(inv: Invoice) -> dict:
    """The bill with what is still returnable on every line, and whether a return may be made now."""
    back = _returned_by_line(inv.id)
    lines = []
    for l in inv.lines.all():
        done = back.get(l.id, 0)
        lines.append({"line_id": l.id, "product_id": str(l.product_id), "name": l.name, "code": l.code, "unit": l.unit,
                      "sold": format_qty(l.qty_milli), "returned": format_qty(done), "left": format_qty(l.qty_milli - done),
                      "left_milli": l.qty_milli - done, "price_paise": l.price_paise, "line_total_paise": l.total_paise})
    if inv.status != "active":
        reason = "This bill is cancelled."
    elif not window_open(inv):
        reason = f"This bill is older than {get_settings()['return_days']} days."
    elif not any(x["left_milli"] > 0 for x in lines):
        reason = "Everything on this bill has already been returned."
    else:
        reason = ""
    return {"invoice_id": str(inv.id), "number": inv.number, "created_at": inv.created_at.isoformat(), "total_paise": inv.total_paise, "pay_method": inv.pay_method,
            "customer_id": str(inv.customer_id) if inv.customer_id else None, "customer_name": inv.customer_name, "customer_phone": inv.customer_phone, "credit_paise": inv.credit_paise, "wallet_paise": inv.wallet_paise, "gift_paise": inv.gift_paise,
            "can_return": not reason, "blocked_reason": reason, "lines": lines}


# ---- output ---------------------------------------------------------------------------------------------------
def line_dict(l: ReturnLine) -> dict:
    return {"name": l.name, "code": l.code, "hsn": l.hsn, "unit": l.unit, "qty": format_qty(l.qty_milli), "price_paise": l.price_paise, "tax_bp": l.tax_bp,
            "gross_paise": l.gross_paise, "discount_paise": l.discount_paise, "tax_paise": l.tax_paise, "total_paise": l.total_paise, "restocked": l.restocked}


def return_dict(r: SalesReturn, lines: bool = True) -> dict:
    out = {"id": str(r.id), "number": r.number, "invoice_id": str(r.invoice_id), "invoice_number": r.invoice_number, "reason": r.reason,
           "refund_method": r.refund_method, "subtotal_paise": r.subtotal_paise, "discount_paise": r.discount_paise, "tax_paise": r.tax_paise,
           "total_paise": r.total_paise, "refund_paise": r.refund_paise, "dues_paise": r.dues_paise, "wallet_back_paise": r.wallet_back_paise, "gift_back_paise": r.gift_back_paise, "customer_name": r.customer_name,
           "customer_phone": r.customer_phone, "actor_name": r.actor_name, "shop": r.shop, "created_at": r.created_at.isoformat()}
    if lines:
        out["lines"] = [line_dict(l) for l in r.lines.all()]
    return out


# ---- making a return ------------------------------------------------------------------------------------------
def _take_number() -> tuple[int, str]:
    """Call inside the transaction (SQLite's write lock keeps two returns from getting one number)."""
    row, _ = Setting.objects.get_or_create(key="return_next", defaults={"value": "1"})
    seq = int(row.value)
    Setting.objects.filter(key="return_next").update(value=str(seq + 1))
    return seq, make_number(seq)


def _clean_items(raw, inv: Invoice) -> list[tuple]:
    if not isinstance(raw, list) or not raw:
        raise ReturnsError("NO_ITEMS", "Choose the items that are coming back.")
    by_id = {l.id: l for l in inv.lines.all()}
    units = catalog_conf.units(include_hidden=True)
    seen, out = set(), []
    for item in raw:
        if not isinstance(item, dict) or isinstance(item.get("line_id"), bool) or not isinstance(item.get("line_id"), int) or item["line_id"] not in by_id:
            raise ReturnsError("BAD_ITEM", "One of the items is not on this bill.")
        line = by_id[item["line_id"]]
        if line.id in seen:
            raise ReturnsError("BAD_ITEM", f"{line.name} is listed twice.")
        seen.add(line.id)
        try:
            q = parse_qty(item.get("qty"), line.unit, units)
        except CatalogRuleError as exc:
            raise ReturnsError("BAD_QTY", f"{line.name}: {exc}") from None
        if q <= 0:
            raise ReturnsError("BAD_QTY", f"{line.name}: the quantity must be more than zero.")
        out.append((line, q, item.get("restock", True) is not False))
    return out


def create_return(actor, inv: Invoice, data: dict, ip: str = "") -> SalesReturn:
    try:
        reason = clean_reason(data.get("reason"))
    except ValueError as exc:
        raise ReturnsError("BAD_REASON", str(exc)) from None
    method = data.get("refund_method") or ""
    if method and method not in REFUND_METHODS:
        raise ReturnsError("BAD_METHOD", "Refund by cash, UPI, card or store credit.")
    items = _clean_items(data.get("items"), inv)
    with transaction.atomic():
        inv = Invoice.objects.select_for_update().prefetch_related("lines").get(pk=inv.pk)      # two returns of one bill at once are taken one after the other
        if inv.status != "active":
            raise ReturnsError("CANCELLED", "This bill is cancelled, there is nothing to return.", 409)
        if not window_open(inv):
            raise ReturnsError("TOO_OLD", f"This bill is older than {get_settings()['return_days']} days. Change the return days in Settings to accept it.", 409)
        back = _returned_by_line(inv.id)
        figures, totals = [], dict(gross=0, disc=0, tax=0, total=0)
        for line, q, restock in items:
            before = back.get(line.id, 0)
            if before + q > line.qty_milli:
                raise ReturnsError("TOO_MANY", f"{line.name}: only {format_qty(line.qty_milli - before)} {line.unit} can still be returned.", 409)
            f = {k: share(v, before, q, line.qty_milli) for k, v in (("gross", line.gross_paise), ("disc", line.discount_paise), ("tax", line.tax_paise), ("total", line.total_paise))}
            for k in totals:
                totals[k] += f[k]
            figures.append((line, q, restock, f))
        dues_room = 0
        if inv.credit_paise and inv.customer_id:
            cust = Customer.objects.select_for_update().filter(pk=inv.customer_id).first()
            owed = cust.balance_paise if cust else 0
            dues_room = max(0, min(inv.credit_paise - _dues_returned(inv.id), owed))
        off_dues, refund = split_refund(totals["total"], dues_room)
        done = SalesReturn.objects.filter(invoice_id=inv.id).aggregate(t=Sum("total_paise"), w=Sum("wallet_back_paise"), g=Sum("gift_back_paise"))
        wallet_back, gift_back = prepaid_back(inv.total_paise, inv.wallet_paise, inv.gift_paise, done["t"] or 0, totals["total"], done["w"] or 0, done["g"] or 0)
        if wallet_back + gift_back > refund:                    # the udhaar part is cancelled first; what is paid in advance comes next
            gift_back = min(gift_back, refund)
            wallet_back = min(wallet_back, refund - gift_back)
        refund -= wallet_back + gift_back                       # only the rest is money handed back
        if refund and not method:
            raise ReturnsError("NEED_METHOD", f"Choose how the {refund / 100:.2f} rupees go back to the customer: cash, UPI, card or store credit.")
        if method == "credit" and refund and not inv.customer_id:
            raise ReturnsError("NEED_CUSTOMER", "Store credit needs a saved customer on the bill. Refund by cash, UPI or card instead.")
        if not refund:
            method = ""
        seq, number = _take_number()
        ret = SalesReturn.objects.create(
            number=number, seq=seq, invoice_id=inv.id, invoice_number=inv.number, reason=reason, refund_method=method, wallet_back_paise=wallet_back, gift_back_paise=gift_back,
            subtotal_paise=totals["gross"], discount_paise=totals["disc"], tax_paise=totals["tax"], total_paise=totals["total"], refund_paise=refund, dues_paise=off_dues,
            customer_name=inv.customer_name, customer_phone=inv.customer_phone, customer_id=inv.customer_id,
            actor_id=str(actor.id) if actor else "", actor_name=getattr(actor, "email", "") or "", shop=inv.shop)
        for line, q, restock, f in figures:
            ReturnLine.objects.create(
                ret=ret, invoice_line_id=line.id, product_id=line.product_id, name=line.name, code=line.code, hsn=line.hsn, unit=line.unit, qty_milli=q,
                price_paise=line.price_paise, cost_paise=line.cost_paise, tax_bp=line.tax_bp, tax_inclusive=line.tax_inclusive, gross_paise=f["gross"], discount_paise=f["disc"], tax_paise=f["tax"],
                total_paise=f["total"], restocked=restock)
            p = Product.objects.filter(pk=line.product_id).first() if restock else None
            if p is not None and p.track_stock:
                catalog.adjust_stock(actor, p, f"+{format_qty(q)}", "return", number, ip, system=True)
        if wallet_back and inv.customer_id:
            customers.post_entry(inv.customer_id, "return_cred", -wallet_back, actor=actor, invoice_id=inv.id, ref=number, note=f"Return of {inv.number}")
        if gift_back:
            gc = conf.giftcards()
            if gc is None:
                raise ReturnsError("GIFTCARDS_OFF", "Gift cards are not switched on, so the gift card cannot be refunded.", 409)
            gc.give_back(actor, inv.id, number, gift_back)
        if refund and method == "credit":
            customers.post_entry(inv.customer_id, "return_cred", -refund, actor=actor, invoice_id=inv.id, ref=number, note=f"Return of {inv.number}")
        if off_dues and inv.customer_id:
            customers.post_entry(inv.customer_id, "sale_return", -off_dues, actor=actor, invoice_id=inv.id, ref=number, note=f"Return of {inv.number}")
        hooks = conf.loyalty()
        if hooks is not None and inv.customer_id:                  # the points the bill earned shrink with the share of goods that came back
            returned = SalesReturn.objects.filter(invoice_id=inv.id).aggregate(t=Sum("total_paise"))["t"] or 0
            hooks.return_points(actor, inv.id, number, returned, inv.total_paise)
    conf.audit("return.created", actor=actor, target_type="sales_return", target_id=ret.id,
               detail={"number": number, "invoice": inv.number, "total_paise": ret.total_paise, "refund_paise": refund, "dues_paise": off_dues, "wallet_back_paise": wallet_back, "gift_back_paise": gift_back, "reason": reason}, ip=ip)
    return ret


# ---- reading --------------------------------------------------------------------------------------------------
def get_return(pk) -> SalesReturn | None:
    return SalesReturn.objects.prefetch_related("lines").filter(pk=pk).first() if catalog.valid_id(pk) else None


def list_returns(*, q: str = "", invoice_id: str = "", limit: int = 50, offset: int = 0):
    rows = SalesReturn.objects.all()
    if q:
        from django.db.models import Q
        rows = rows.filter(Q(number__icontains=q) | Q(invoice_number__icontains=q) | Q(customer_name__icontains=q) | Q(customer_phone__icontains=q))
    if invoice_id and catalog.valid_id(invoice_id):
        rows = rows.filter(invoice_id=invoice_id)
    return list(rows[offset:offset + limit]), rows.count()


def for_invoice(invoice_id) -> list[SalesReturn]:
    return list(SalesReturn.objects.prefetch_related("lines").filter(invoice_id=invoice_id).order_by("seq"))
