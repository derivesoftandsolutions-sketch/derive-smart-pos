"""Customers and their credit account. `post_entry` is the only place a balance changes."""
import uuid

from django.db import transaction
from django.db.models import Q, Sum

from ..core import RuleError, clean_email, clean_gstin, clean_state, clean_method, clean_name, clean_paise, clean_phone, clean_text
from . import conf
from .models import CreditEntry, Customer


class CustomersError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except RuleError as exc:
        raise CustomersError(exc.code, exc.message) from None


def valid_id(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


def customer_dict(c: Customer) -> dict:
    return {"id": str(c.id), "name": c.name, "phone": c.phone, "email": c.email, "address": c.address, "gstin": c.gstin, "state_code": c.state_code, "note": c.note, "credit_limit_paise": c.credit_limit_paise,
            "balance_paise": c.balance_paise, "is_active": c.is_active, "created_at": c.created_at.isoformat()}


def entry_dict(e: CreditEntry) -> dict:
    return {"id": e.id, "kind": e.kind, "amount_paise": e.amount_paise, "method": e.method, "invoice_id": str(e.invoice_id) if e.invoice_id else None,
            "ref": e.ref, "note": e.note, "by": e.by, "at": e.at.isoformat()}


def get_customer(pk) -> Customer | None:
    return Customer.objects.filter(pk=pk).first() if valid_id(pk) else None


def list_customers(*, q: str = "", due: bool = False, active: str = "1", limit: int = 50, offset: int = 0) -> tuple[list[Customer], int, int]:
    """(customers, how many match, total owed by everybody). The total ignores the search so the dashboard number is always the whole shop's."""
    qs = Customer.objects.all()
    if active == "1":
        qs = qs.filter(is_active=True)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q))
    if due:
        qs = qs.filter(balance_paise__gt=0)
    owed = Customer.objects.filter(balance_paise__gt=0).aggregate(t=Sum("balance_paise"))["t"] or 0
    return list(qs.order_by("-balance_paise", "name")[offset:offset + limit] if due else qs[offset:offset + limit]), qs.count(), owed


def ids_matching(q: str) -> list:
    """Ids of customers whose name, mobile or email has this text: lets the invoice search find bills made before the bill kept the email."""
    return list(Customer.objects.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q)).values_list("pk", flat=True)[:500])


def _same_phone(phone: str, exclude=None) -> bool:
    return bool(phone) and Customer.objects.filter(phone=phone).exclude(pk=exclude).exists()


def _gst(data: dict) -> dict:
    """GSTIN and state, checked together: a GSTIN starts with its state's code, and a registered customer's state is that code."""
    gstin = clean_gstin(data.get("gstin"))
    state = clean_state(data.get("state_code"))
    if gstin:
        if state and state != gstin[:2]:
            raise RuleError("GSTIN_STATE", "The GSTIN belongs to a different state than the one chosen.")
        state = gstin[:2]
    return {"gstin": gstin, "state_code": state}


def create_customer(actor, data: dict, ip: str = "") -> Customer:
    def build():
        return dict(name=clean_name(data.get("name")), phone=clean_phone(data.get("phone")), email=clean_email(data.get("email")), address=clean_text(data.get("address"), 200, "The address"),
                    **_gst(data), note=clean_text(data.get("note"), 200, "The note"), credit_limit_paise=clean_paise(data.get("credit_limit_paise", 0), "Credit limit"))
    f = _wrap(build)
    if _same_phone(f["phone"]):
        raise CustomersError("DUPLICATE_PHONE", "A customer with this phone number already exists.", 409)
    c = Customer.objects.create(**f)
    conf.audit("customer.created", actor=actor, target_type="customer", target_id=c.id, detail={"name": c.name}, ip=ip)
    return c


def update_customer(actor, c: Customer, data: dict, ip: str = "") -> Customer:
    changes: dict = {}
    def build():
        if "name" in data: changes["name"] = clean_name(data["name"])
        if "phone" in data: changes["phone"] = clean_phone(data["phone"])
        if "email" in data: changes["email"] = clean_email(data["email"])
        if "address" in data: changes["address"] = clean_text(data["address"], 200, "The address")
        if "note" in data: changes["note"] = clean_text(data["note"], 200, "The note")
        if "gstin" in data or "state_code" in data:
            changes.update(_gst({"gstin": data.get("gstin", c.gstin), "state_code": data.get("state_code", c.state_code)}))
        if "credit_limit_paise" in data: changes["credit_limit_paise"] = clean_paise(data["credit_limit_paise"], "Credit limit")
        if "is_active" in data:
            if not isinstance(data["is_active"], bool):
                raise RuleError("BAD_VALUE", "Active is on or off.")
            changes["is_active"] = data["is_active"]
    _wrap(build)
    if "phone" in changes and _same_phone(changes["phone"], c.pk):
        raise CustomersError("DUPLICATE_PHONE", "A customer with this phone number already exists.", 409)
    before = {k: getattr(c, k) for k in changes}
    for k, v in changes.items():
        setattr(c, k, v)
    c.save(update_fields=list(changes) or None)
    if changes:
        conf.audit("customer.updated", actor=actor, target_type="customer", target_id=c.id, detail={"before": before, "after": changes}, ip=ip)
    return c


def post_entry(customer_id, kind: str, amount_paise: int, *, actor=None, method: str = "", invoice_id=None, ref: str = "", note: str = "") -> CreditEntry:
    """Add a line to the account and move the balance in the same step. Call inside a transaction; the customer row is locked so two
    bills at once cannot both pass the credit-limit check."""
    with transaction.atomic():
        c = Customer.objects.select_for_update().get(pk=customer_id)
        e = CreditEntry.objects.create(customer=c, kind=kind, amount_paise=amount_paise, method=method, invoice_id=invoice_id, ref=ref[:40],
                                       note=note[:200], by=getattr(actor, "email", "") or "")
        c.balance_paise += amount_paise
        c.save(update_fields=["balance_paise"])
    return e


def check_can_owe(customer_id, extra_paise: int) -> Customer:
    """Lock the customer and refuse when the new credit would pass their limit. Returns the locked row. Call inside the bill's transaction."""
    c = Customer.objects.select_for_update().filter(pk=customer_id).first() if valid_id(customer_id) else None
    if c is None:
        raise CustomersError("BAD_CUSTOMER", "Choose the customer for this udhaar bill.")
    if not c.is_active:
        raise CustomersError("CUSTOMER_HIDDEN", f"{c.name} is hidden. Show the customer again to sell on credit.")
    if c.credit_limit_paise and c.balance_paise + extra_paise > c.credit_limit_paise:
        room = max(0, c.credit_limit_paise - c.balance_paise)
        raise CustomersError("CREDIT_LIMIT", f"{c.name} can owe at most {_rupees(c.credit_limit_paise)}; {_rupees(room)} is still free.", 409)
    return c


def use_advance(customer_id, amount_paise: int) -> Customer:
    """Lock the customer and refuse when their store credit (advance) is less than the amount. Call inside the bill's transaction."""
    c = Customer.objects.select_for_update().filter(pk=customer_id).first() if valid_id(customer_id) else None
    if c is None or not c.is_active:
        raise CustomersError("BAD_CUSTOMER", "Choose an active customer whose store credit pays this bill.")
    if -c.balance_paise < amount_paise:
        have = max(0, -c.balance_paise)
        raise CustomersError("NO_CREDIT", f"{c.name} has only {_rupees(have)} store credit; this bill is {_rupees(amount_paise)}.", 409)
    return c


def _rupees(paise: int) -> str:
    return f"₹{paise // 100:,}.{paise % 100:02d}"


def statement(c: Customer, limit: int = 100) -> list[CreditEntry]:
    return list(c.entries.all()[:limit])


def receive_payment(actor, c: Customer, data: dict, ip: str = "") -> CreditEntry:
    amount = _wrap(clean_paise, data.get("amount_paise"), "Amount received", allow_zero=False)
    method = _wrap(clean_method, data.get("method"))
    note = _wrap(clean_text, data.get("note"), 200, "The note")
    e = post_entry(c.pk, "payment", -amount, actor=actor, method=method, note=note)
    conf.audit("customer.payment", actor=actor, target_type="customer", target_id=c.id, detail={"amount_paise": amount, "method": method}, ip=ip)
    return e


def adjust(actor, c: Customer, data: dict, ip: str = "") -> CreditEntry:
    """A correction or write-off by the manager: a signed amount and a reason that must be written."""
    amount = _wrap(clean_paise, data.get("amount_paise"), "Amount", allow_zero=False, signed=True)
    note = _wrap(clean_text, data.get("note"), 200, "The reason")
    if len(note) < 3:
        raise CustomersError("BAD_REASON", "Write the reason for this correction (at least 3 letters).")
    e = post_entry(c.pk, "adjust", amount, actor=actor, note=note)
    conf.audit("customer.adjusted", actor=actor, target_type="customer", target_id=c.id, detail={"amount_paise": amount, "note": note}, ip=ip)
    return e
