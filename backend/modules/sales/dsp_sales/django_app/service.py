"""Sales: make a bill, find bills, cancel a bill. One transaction per bill: stock, invoice number and the bill itself succeed or fail together."""
import uuid
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from dsp_catalog.core import RuleError as CatalogRuleError, format_qty, parse_qty
from dsp_catalog.django_app import conf as catalog_conf, service as catalog
from dsp_catalog.django_app.models import Product
from dsp_customers.django_app import service as customers
from dsp_offers.django_app import service as offers
from dsp_store.django_app.service import profile_dict

from ..core import MAX_INVOICE_NUMBER, PAY_METHODS, Line, bill_totals, clean_prefix, discount_paise, make_number
from . import conf
from .models import Invoice, InvoiceLine, Setting

MAX_LINES = 200
DEFAULTS = {"invoice_prefix": "INV", "invoice_digits": "5"}


class SalesError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


# ---- settings -------------------------------------------------------------------------------------------------
def get_settings() -> dict:
    merged = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    seq = int(Setting.objects.filter(key="invoice_next").values_list("value", flat=True).first() or 1)
    shared = conf.shared_prefix()
    prefix, digits = shared or merged["invoice_prefix"], int(merged["invoice_digits"])
    return {"invoice_prefix": prefix, "invoice_prefix_shared": bool(shared), "invoice_digits": digits, "next_number": make_number(prefix, seq, digits)}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    before = get_settings()
    new = {}
    try:
        if "invoice_prefix" in data:
            wanted = clean_prefix(data["invoice_prefix"])
            if conf.shared_prefix() and wanted != conf.shared_prefix():
                raise SalesError("BAD_SETTING", f"The shop code {conf.shared_prefix()} starts every bill number. Change it in Store Settings, Shop details.")
            if not conf.shared_prefix():
                new["invoice_prefix"] = wanted
    except ValueError as exc:
        raise SalesError("BAD_SETTING", str(exc)) from None
    if "invoice_digits" in data:
        v = data["invoice_digits"]
        if isinstance(v, bool) or not isinstance(v, (int, str)) or not str(v).strip().isdigit() or not 1 <= int(v) <= 10:
            raise SalesError("BAD_SETTING", "The number of digits is from 1 to 10.")
        new["invoice_digits"] = str(int(v))
    prefix = new.get("invoice_prefix", before["invoice_prefix"])
    digits = int(new.get("invoice_digits", before["invoice_digits"]))
    if len(prefix) + digits > MAX_INVOICE_NUMBER:
        raise SalesError("BAD_SETTING", f"An invoice number can have at most {MAX_INVOICE_NUMBER} characters (the GST limit).")
    with transaction.atomic():
        for key, value in new.items():
            Setting.objects.update_or_create(key=key, defaults={"value": value})
    after = get_settings()
    changes = {k: [before[k], after[k]] for k in ("invoice_prefix", "invoice_digits") if before[k] != after[k]}
    if changes:
        conf.audit("sales.settings_changed", actor=actor, target_type="sales_settings", target_id="sales", detail=changes, ip=ip)
    return after


def _take_number() -> tuple[int, str]:
    """The next invoice number. Call inside the bill's transaction (SQLite takes the write lock there, so two cashiers never get the same one)."""
    row, _ = Setting.objects.get_or_create(key="invoice_next", defaults={"value": "1"})
    seq = int(row.value)
    Setting.objects.filter(key="invoice_next").update(value=str(seq + 1))
    s = get_settings()
    return seq, make_number(s["invoice_prefix"], seq, s["invoice_digits"])


# ---- output ---------------------------------------------------------------------------------------------------
def line_dict(l: InvoiceLine, with_cost: bool) -> dict:
    out = {"name": l.name, "code": l.code, "hsn": l.hsn, "unit": l.unit, "qty": format_qty(l.qty_milli), "qty_milli": l.qty_milli,
           "price_paise": l.price_paise, "tax_bp": l.tax_bp, "tax_inclusive": l.tax_inclusive, "gross_paise": l.gross_paise,
           "discount_paise": l.discount_paise, "tax_paise": l.tax_paise, "total_paise": l.total_paise}
    if with_cost:
        out["cost_paise"] = l.cost_paise
    return out


def _profit(inv: Invoice) -> tuple[int, int]:
    """(profit in paise on lines whose purchase price was known, number of lines where it was not). Profit counts sales before GST."""
    total, unknown = 0, 0
    for l in inv.lines.all():
        p = line_profit(l)
        if p is None:
            unknown += 1
        else:
            total += p
    return total, unknown


def line_profit(l: InvoiceLine) -> int | None:
    """Profit on one bill line in paise, before GST; None when the purchase price was not known on the day."""
    if l.cost_paise is None:
        return None
    revenue = l.gross_paise - l.discount_paise - (l.tax_paise if l.tax_inclusive else 0)  # a price with GST on top is already before GST
    return revenue - round_half(l.cost_paise * l.qty_milli, 1000)


def round_half(a: int, b: int) -> int:
    return (2 * a + b) // (2 * b)


def invoice_dict(inv: Invoice, with_cost: bool = False, lines: bool = True) -> dict:
    out = {"id": str(inv.id), "number": inv.number, "status": inv.status, "created_at": inv.created_at.isoformat(), "cashier_name": inv.cashier_name, "counter_name": inv.counter_name,
           "subtotal_paise": inv.subtotal_paise, "discount_paise": inv.discount_paise, "tax_paise": inv.tax_paise, "total_paise": inv.total_paise,
           "pay_method": inv.pay_method, "cash_given_paise": inv.cash_given_paise, "wallet_paise": inv.wallet_paise, "gift_paise": inv.gift_paise, "gift_code": inv.gift_code,
           "change_paise": inv.cash_given_paise - (inv.total_paise - inv.wallet_paise - inv.gift_paise) if inv.cash_given_paise is not None and inv.pay_method == "cash" else None,
           "customer_id": str(inv.customer_id) if inv.customer_id else None, "credit_paise": inv.credit_paise, "paid_paise": inv.total_paise - inv.credit_paise,
           "customer_name": inv.customer_name, "customer_phone": inv.customer_phone, "customer_email": inv.customer_email, "customer_gstin": inv.customer_gstin, "place_of_supply": inv.place_of_supply, "shop": inv.shop,
           "offer_discount_paise": inv.offer_discount_paise, "loyalty": inv.loyalty, "offers": inv.offers, "coupon_code": inv.coupon_code, "gifts": inv.gifts,
           "cancelled_at": inv.cancelled_at.isoformat() if inv.cancelled_at else None, "cancelled_by": inv.cancelled_by, "cancel_reason": inv.cancel_reason}
    if lines:
        out["lines"] = [line_dict(l, with_cost) for l in inv.lines.all()]
    if with_cost:
        out["profit_paise"], out["profit_unknown_lines"] = _profit(inv)
    return out


def _shop_snapshot() -> dict:
    s = profile_dict()
    place = ", ".join(x for x in (s["city"], s["state_name"], s["pincode"]) if x)
    return {k: s[k] for k in ("name", "address", "gstin", "phone", "state_code", "footer", "terms", "upi_id")} | {"place": place}


# ---- making a bill --------------------------------------------------------------------------------------------
def _clean_lines(raw) -> list[tuple[Product, int]]:
    if not isinstance(raw, list) or not raw:
        raise SalesError("EMPTY_BILL", "Add at least one product to the bill.")
    if len(raw) > MAX_LINES:
        raise SalesError("TOO_MANY_LINES", f"A bill can have at most {MAX_LINES} lines.")
    units = catalog_conf.units(include_hidden=True)
    merged: dict[str, tuple[Product, int]] = {}
    for item in raw:
        pid = item.get("product_id") if isinstance(item, dict) else None
        if not catalog.valid_id(pid):
            raise SalesError("BAD_PRODUCT", "A product on the bill does not exist.")
        p = Product.objects.select_related("tax").filter(pk=pid).first()
        if p is None:
            raise SalesError("BAD_PRODUCT", "A product on the bill does not exist.")
        if not p.is_active:
            raise SalesError("PRODUCT_HIDDEN", f"{p.name} is hidden and cannot be sold.")
        try:
            qty = parse_qty(item.get("qty"), p.unit, units)
        except CatalogRuleError as exc:
            raise SalesError("BAD_QTY", f"{p.name}: {exc}") from None
        key = str(p.pk)
        merged[key] = (p, merged[key][1] + qty) if key in merged else (p, qty)
    return list(merged.values())


def _scale_detail(data: dict) -> dict:
    """Lines whose quantity came from a weighing scale: kept in the audit entry (product and grams, at most 100) so a disputed weight can be traced."""
    rows = data.get("scale")
    if not isinstance(rows, list):
        return {}
    out = [{"product_id": str(r.get("product_id", ""))[:36], "grams": r["grams"]} for r in rows[:100]
           if isinstance(r, dict) and isinstance(r.get("grams"), int) and not isinstance(r.get("grams"), bool) and 0 < r["grams"] < 10_000_000]
    return {"scale": out} if out else {}


def _prepaid(data: dict, pay: str, total: int) -> tuple[int, int, str]:
    """(store credit used, gift card used, gift card code). Both are paise taken off the bill before cash, UPI, card or udhaar."""
    def amount(v, what):
        if v in (None, ""):
            return None
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise SalesError("BAD_AMOUNT", f"{what}: an amount in paise.")
        return v
    gift = data.get("gift")
    code, g = "", 0
    if gift not in (None, "", {}):
        if not isinstance(gift, dict) or not str(gift.get("code") or "").strip():
            raise SalesError("BAD_GIFT", "Type the gift card code.")
        code = str(gift["code"]).strip().upper()[:24]
        g = amount(gift.get("amount_paise"), "Gift card amount")
        g = total if g is None else g
    elif pay == "giftcard":
        raise SalesError("BAD_GIFT", "Type the gift card code.")
    w = amount(data.get("wallet_paise"), "Store credit amount")
    if w is None:
        w = max(0, total - g) if pay == "wallet" else 0
    if w + g > total:
        raise SalesError("TOO_MUCH", "Store credit and the gift card together are more than the bill.")
    return w, g, code if g else ""


def create_invoice(actor, data: dict, ip: str = "", *, can_discount: bool = True, can_credit: bool = True, counter: tuple[str, str] | None = None) -> Invoice:
    pairs = _clean_lines(data.get("lines"))
    pay = data.get("pay")
    if pay not in PAY_METHODS:
        raise SalesError("BAD_PAYMENT", "Choose cash, UPI, card, udhaar, store credit or gift card.")
    lines = [Line(p.price_paise, qty, p.tax.rate_bp if p.tax_id else 0, p.tax_inclusive) for p, qty in pairs]
    # offers and a coupon are worked out here, from the shop's own rules; the screen's preview is only a preview
    try:
        ev = offers.evaluate([{"product_id": str(p.pk), "category_id": str(p.category_id or ""), "qty_milli": q, "price_paise": p.price_paise} for p, q in pairs],
                             str(data.get("coupon") or ""), strict=True)
    except offers.OffersError as exc:
        raise SalesError(exc.code, exc.message, exc.status) from None
    line_offers, coupon = ev["line_discounts"], ev["coupon"]
    pool = bill_totals(lines, 0, line_offers).subtotal - ev["offers_paise"]      # what is left to discount after the offers
    disc = data.get("discount") or {}
    try:
        discount = discount_paise(disc.get("mode", "amount"), disc.get("value"), pool) if isinstance(disc, dict) else 0
    except ValueError:
        raise SalesError("BAD_DISCOUNT", "Type the discount as a number, like 10 or 12.50.") from None
    if discount and coupon and coupon.get("auto"):
        coupon = None                      # a discount typed by someone allowed to give one wins over the automatic spend discount
    if discount and coupon:
        raise SalesError("COUPON_AND_DISCOUNT", "Use a coupon or a typed discount on one bill, not both.")
    if discount and not can_discount:
        limit_bp = offers.cashier_limit_bp()
        if limit_bp == 0:
            raise SalesError("DISCOUNT_NOT_ALLOWED", "You are not allowed to give a discount.", 403)
        if discount > round_half(pool * limit_bp, 10000):
            raise SalesError("DISCOUNT_LIMIT", f"You can give at most {limit_bp / 100:g}% discount. Ask the manager for more.", 403)
    if coupon:
        discount = coupon["discount_paise"]
    points, points_discount = 0, 0                      # loyalty points used as a discount on top of any coupon or typed discount
    if data.get("redeem_points") not in (None, "", 0):
        hooks = conf.loyalty()
        if hooks is None:
            raise SalesError("LOYALTY_OFF", "Loyalty points are not switched on.", 409)
        points = data["redeem_points"]
        if isinstance(points, bool) or not isinstance(points, int) or points < 0:
            raise SalesError("BAD_POINTS", "Points to use: a whole number.")
        points_discount = hooks.quote(data.get("customer_id"), points, pool - discount)
        discount += points_discount
    totals = bill_totals(lines, discount, line_offers)
    wallet_use, gift_use, gift_code = _prepaid(data, pay, totals.total)
    due = totals.total - wallet_use - gift_use                    # what is left to pay in cash, UPI, card or udhaar
    if due == 0:
        pay = "giftcard" if gift_use and not wallet_use else "wallet"
    elif pay in ("wallet", "giftcard"):
        raise SalesError("BAD_PAYMENT", "Choose how the rest of the bill is paid: cash, UPI, card or udhaar.")
    given = None
    if pay == "cash" and data.get("cash_given") not in (None, ""):
        try:
            given = catalog.parse_rupees(data["cash_given"])
        except CatalogRuleError as exc:
            raise SalesError("BAD_CASH", str(exc)) from None
        if given < due:
            raise SalesError("CASH_SHORT", "The cash received is less than the total.")
    credit, customer_id = 0, None
    if pay == "credit":
        if not conf.feature_allowed("customers"):
            raise SalesError("FEATURE_LOCKED", "Udhaar is not included in your plan.", 403)
        if not can_credit:
            raise SalesError("CREDIT_NOT_ALLOWED", "You are not allowed to sell on udhaar.", 403)
        customer_id = data.get("customer_id")
        paid = 0
        if data.get("paid_now") not in (None, ""):
            try:
                paid = catalog.parse_rupees(data["paid_now"])
            except CatalogRuleError as exc:
                raise SalesError("BAD_PAID_NOW", str(exc)) from None
        if paid >= due:
            raise SalesError("BAD_PAYMENT", "The customer pays the full amount now: choose cash, UPI or card instead of udhaar.")
        credit = due - paid
    name = str(data.get("customer_name") or "").strip()[:80]
    phone = str(data.get("customer_phone") or "").strip()[:20]
    email = ""
    known = None                                      # a saved customer picked for a bill that is not on udhaar
    if wallet_use and data.get("customer_id") in (None, ""):
        raise SalesError("BAD_CUSTOMER", "Choose the customer whose store credit pays this bill.")
    if not credit and data.get("customer_id") not in (None, ""):
        if not conf.feature_allowed("customers"):
            raise SalesError("FEATURE_LOCKED", "Customers are not included in your plan.", 403)
        if not can_credit:
            raise SalesError("CUSTOMER_NOT_ALLOWED", "You are not allowed to add a customer to a bill.", 403)
        known = customers.get_customer(data.get("customer_id"))
        if known is None or not known.is_active:
            raise SalesError("BAD_CUSTOMER", "Choose a customer from the list, or add a new one.")
        name, phone, email = known.name, known.phone, known.email
    actor_name = getattr(actor, "email", "") or ""

    with transaction.atomic():
        if credit:
            try:
                cust = customers.check_can_owe(customer_id, credit)        # locks the customer; refuses a bill past their limit
            except customers.CustomersError as exc:
                raise SalesError(exc.code, exc.message, exc.status) from None
            name, phone, email = cust.name, cust.phone, cust.email
        if wallet_use:
            try:
                customers.use_advance((cust if credit else known).pk, wallet_use)      # locks the customer; refuses when the store credit is not enough
            except customers.CustomersError as exc:
                raise SalesError(exc.code, exc.message, exc.status) from None
        seq, number = _take_number()
        buyer = cust if credit else known
        shop = _shop_snapshot()
        inv = Invoice.objects.create(
            number=number, seq=seq, cashier_id=str(actor.id) if actor else "", cashier_name=actor_name,
            counter_id=counter[0] if counter else "", counter_name=(counter[1] if counter else "")[:80],
            subtotal_paise=totals.subtotal, discount_paise=totals.discount, tax_paise=totals.tax, total_paise=totals.total,
            pay_method=pay, cash_given_paise=given, wallet_paise=wallet_use, gift_paise=gift_use, gift_code=gift_code, customer_name=name, customer_phone=phone, customer_email=email, shop=shop,
            customer_gstin=buyer.gstin if buyer else "", place_of_supply=(buyer.state_code if buyer and buyer.state_code else shop["state_code"]),
            customer_id=cust.pk if credit else (known.pk if known else None), credit_paise=credit,
            offer_discount_paise=ev["offers_paise"], offers=ev["applied"], coupon_code=coupon["code"] if coupon else "")
        if coupon:
            try:
                offers.redeem_coupon(coupon["code"], inv.id, coupon["discount_paise"])     # locks the coupon: the last use cannot be taken twice
            except offers.OffersError as exc:
                raise SalesError(exc.code, exc.message, exc.status) from None
        hooks = conf.loyalty()
        cid = cust.pk if credit else (known.pk if known else None)
        if hooks is not None and cid:
            inv.loyalty = hooks.settle(actor, cid, inv.id, number, redeemed=points, discount_paise=points_discount, total_paise=totals.total)
            inv.save(update_fields=["loyalty"])
        gifts = offers.give_gifts(ev["gifts"], inv.id)
        if gifts:
            inv.gifts = gifts
            inv.save(update_fields=["gifts"])
        if credit:
            customers.post_entry(cust.pk, "sale", credit, actor=actor, invoice_id=inv.id, ref=number)
        if wallet_use:
            customers.post_entry(buyer.pk, "wallet_use", wallet_use, actor=actor, invoice_id=inv.id, ref=number)
        if gift_use:
            gc = conf.giftcards()
            if gc is None:
                raise SalesError("GIFTCARDS_OFF", "Gift cards are not switched on.", 409)
            gc.use(actor, gift_code, gift_use, inv.id, number)                 # locks the card; raises SalesError with a plain message when it cannot pay
        for i, ((p, qty), r) in enumerate(zip(pairs, totals.lines)):
            InvoiceLine.objects.create(
                invoice=inv, position=i, product_id=p.pk, name=p.name, code=p.code or "", hsn=p.hsn, unit=p.unit, qty_milli=qty,
                price_paise=p.price_paise, cost_paise=p.cost_paise, tax_bp=p.tax.rate_bp if p.tax_id else 0, tax_inclusive=p.tax_inclusive,
                gross_paise=r.gross, discount_paise=r.discount, tax_paise=r.tax, total_paise=r.total)
            if p.track_stock:
                try:
                    catalog.adjust_stock(actor, p, f"-{format_qty(qty)}", "sale", number, ip, system=True)
                except catalog.CatalogError as exc:
                    if exc.code == "WOULD_GO_NEGATIVE":
                        raise SalesError("STOCK_SHORT", f"{p.name}: {exc.message}", 409) from None
                    raise SalesError(exc.code, exc.message, exc.status) from None
    conf.audit("invoice.created", actor=actor, target_type="invoice", target_id=inv.id,
               detail={"number": number, "total_paise": inv.total_paise, "lines": len(pairs), "pay": pay, "discount_paise": inv.discount_paise, "credit_paise": credit, **_scale_detail(data)}, ip=ip)
    return inv


# ---- finding bills --------------------------------------------------------------------------------------------
def _day(text: str):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def list_invoices(*, q: str = "", status: str = "", day_from: str = "", day_to: str = "", cashier_id: str = "", limit: int = 50, offset: int = 0):
    qs = Invoice.objects.all()
    if cashier_id:
        qs = qs.filter(cashier_id=cashier_id)
    if status in ("active", "cancelled"):
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(customer_name__icontains=q) | Q(customer_phone__icontains=q) | Q(customer_email__icontains=q) | Q(customer_id__in=customers.ids_matching(q)))
    if (d := _day(day_from)):
        qs = qs.filter(created_at__date__gte=d)
    if (d := _day(day_to)):
        qs = qs.filter(created_at__date__lte=d)
    total = qs.count()
    return list(qs.prefetch_related("lines")[offset:offset + limit]), total


def get_invoice(pk) -> Invoice | None:
    return Invoice.objects.prefetch_related("lines").filter(pk=pk).first() if catalog.valid_id(pk) else None


# ---- cancelling -----------------------------------------------------------------------------------------------
def cancel_invoice(actor, inv: Invoice, reason, ip: str = "") -> Invoice:
    text = reason.strip() if isinstance(reason, str) else ""
    if len(text) < 3 or len(text) > 200:
        raise SalesError("BAD_REASON", "Write why the bill is cancelled (3 to 200 characters).")
    with transaction.atomic():
        inv = Invoice.objects.select_for_update().get(pk=inv.pk)
        if inv.status == "cancelled":
            raise SalesError("ALREADY_CANCELLED", "This bill is already cancelled.", 409)
        for l in inv.lines.all():
            p = Product.objects.filter(pk=l.product_id).first()
            if p is not None and p.track_stock:
                catalog.adjust_stock(actor, p, format_qty(l.qty_milli), "sale_cancel", inv.number, ip, system=True)
        inv.status, inv.cancelled_at, inv.cancel_reason = "cancelled", timezone.now(), text
        inv.cancelled_by = getattr(actor, "email", "") or ""
        inv.save(update_fields=["status", "cancelled_at", "cancel_reason", "cancelled_by"])
        offers.release_coupon(inv.id)               # a coupon this bill used can be used again
        offers.release_gifts(inv.id)                # the gifts go back on the shelf
        if inv.loyalty and (hooks := conf.loyalty()) is not None:
            hooks.reverse(actor, inv.id, inv.number)      # the points it earned come off, the points it used come back
        if inv.wallet_paise and inv.customer_id:   # the store credit goes back to the customer
            customers.post_entry(inv.customer_id, "wallet_back", -inv.wallet_paise, actor=actor, invoice_id=inv.id, ref=inv.number, note=text)
        if inv.gift_paise and (gc := conf.giftcards()) is not None:       # and the gift card gets its money back
            gc.restore(actor, inv.id, inv.number)
        if inv.credit_paise and inv.customer_id:   # the customer no longer owes for this bill
            customers.post_entry(inv.customer_id, "sale_cancel", -inv.credit_paise, actor=actor, invoice_id=inv.id, ref=inv.number, note=text)
    conf.audit("invoice.cancelled", actor=actor, target_type="invoice", target_id=inv.id, detail={"number": inv.number, "reason": text, "total_paise": inv.total_paise}, ip=ip)
    return inv
