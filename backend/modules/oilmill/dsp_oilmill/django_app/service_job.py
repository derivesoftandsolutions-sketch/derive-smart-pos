"""Job work: a customer brings seed, the mill presses it for a charge, the customer collects oil and cake."""
from django.db import transaction
from django.utils import timezone

from ..core import RuleError, clean_text, job_charge, paise, positive_milli
from . import conf
from .models import Counter, ExpellerRate, JobWork
from .service import OilError, _product, _rule, require_on

STATES = ("received", "pressed", "delivered", "cancelled")


# ---- rates ----
def rate_dict(r: ExpellerRate) -> dict:
    return {"id": str(r.id), "seed": {"id": str(r.seed_product_id), "name": r.seed_product.name}, "rate_paise": r.rate_paise,
            "service": {"id": str(r.service_product_id), "name": r.service_product.name} if r.service_product_id else None, "is_active": r.is_active}


def list_rates() -> list[dict]:
    return [rate_dict(r) for r in ExpellerRate.objects.select_related("seed_product", "service_product")]


def save_rate(actor, data: dict, rate: ExpellerRate | None = None, ip: str = "") -> ExpellerRate:
    require_on()
    try:
        value = paise(data["rate_paise"], "Rate per kg") if "rate_paise" in data or rate is None else rate.rate_paise
    except KeyError:
        raise OilError("BAD_AMOUNT", "Enter the rate per kg.") from None
    except RuleError as exc:
        raise _rule(exc) from None
    if rate is None:
        seed = _product(data.get("seed_product_id"), "seed")
        if ExpellerRate.objects.filter(seed_product=seed, is_active=True).exists():
            raise OilError("DUPLICATE", "That seed already has a rate. Edit it instead.", 409)
        rate = ExpellerRate(seed_product=seed)
    rate.rate_paise = value
    if "service_product_id" in data:
        rate.service_product = _product(data["service_product_id"], "service product") if data["service_product_id"] else None
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise OilError("BAD_VALUE", "On or off.")
        rate.is_active = data["is_active"]
    rate.save()
    conf.audit("oilmill.rate_saved", actor=actor, target_type="rate", target_id=rate.id, detail={"rate_paise": rate.rate_paise}, ip=ip)
    return ExpellerRate.objects.select_related("seed_product", "service_product").get(pk=rate.pk)


def get_rate(pk) -> ExpellerRate | None:
    try:
        return ExpellerRate.objects.select_related("seed_product", "service_product").get(pk=pk)
    except (ExpellerRate.DoesNotExist, ValueError):
        return None


# ---- jobs ----
def job_dict(j: JobWork) -> dict:
    rate = ExpellerRate.objects.filter(seed_product_id=j.seed_product_id, is_active=True).select_related("service_product").first()
    svc = rate.service_product_id if rate and rate.service_product_id else None
    return {"id": str(j.id), "number": j.number, "state": j.state, "customer_name": j.customer_name, "customer_phone": j.customer_phone,
            "seed": {"id": str(j.seed_product_id), "name": j.seed_product.name}, "seed_milli": j.seed_milli, "oil_milli": j.oil_milli, "cake_milli": j.cake_milli,
            "yield_bp": (j.oil_milli * 10000 // j.seed_milli) if j.oil_milli is not None and j.seed_milli else None,
            "rate_paise": j.rate_paise, "charge_paise": j.charge_paise, "bill_ref": j.bill_ref, "note": j.note, "service_product_id": str(svc) if svc else None,
            "by": j.actor_name, "at": j.created_at.isoformat(), "pressed_at": j.pressed_at.isoformat() if j.pressed_at else None,
            "delivered_at": j.delivered_at.isoformat() if j.delivered_at else None}


def list_jobs(*, state: str = "", q: str = "", limit: int = 50, offset: int = 0) -> dict:
    qs = JobWork.objects.select_related("seed_product")
    if state in STATES:
        qs = qs.filter(state=state)
    elif state == "open":
        qs = qs.filter(state__in=("received", "pressed"))
    if q.strip():
        t = q.strip()
        qs = qs.filter(customer_name__icontains=t) | qs.filter(customer_phone__icontains=t) | qs.filter(number__icontains=t)
    return {"total": qs.count(), "items": [job_dict(j) for j in qs.order_by("-created_at")[offset:offset + limit]]}


def get_job(pk) -> JobWork | None:
    try:
        return JobWork.objects.select_related("seed_product").get(pk=pk)
    except (JobWork.DoesNotExist, ValueError):
        return None


def create_job(actor, data: dict, ip: str = "") -> JobWork:
    require_on()
    try:
        name = clean_text(data.get("customer_name"), "Customer name", maxlen=120, required=True)
        phone = clean_text(data.get("customer_phone", ""), "Phone", maxlen=20)
        note = clean_text(data.get("note", ""), "Note", maxlen=200)
        seed_milli = positive_milli(data.get("seed_milli"), "Seed quantity")
    except RuleError as exc:
        raise _rule(exc) from None
    seed = _product(data.get("seed_product_id"), "seed")
    rate = ExpellerRate.objects.filter(seed_product=seed, is_active=True).first()
    if rate is None:
        raise OilError("NO_RATE", f"Set the expeller charge for {seed.name} first.", 409)
    with transaction.atomic():
        day = timezone.localdate()
        c, _ = Counter.objects.select_for_update().get_or_create(day=day)
        c.last += 1
        c.save(update_fields=["last"])
        number = f"JW-{day:%d%m%y}-{c.last:03d}"
        j = JobWork.objects.create(number=number, customer_name=name, customer_phone=phone, seed_product=seed, seed_milli=seed_milli, rate_paise=rate.rate_paise,
                                   charge_paise=job_charge(seed_milli, rate.rate_paise), note=note, actor_name=getattr(actor, "email", ""))
    conf.audit("oilmill.job_received", actor=actor, target_type="job", target_id=j.id, detail={"number": number, "seed_milli": seed_milli}, ip=ip)
    return get_job(j.pk)


def _locked(j: JobWork) -> JobWork:
    return JobWork.objects.select_for_update().get(pk=j.pk)


def press_job(actor, j: JobWork, data: dict, ip: str = "") -> JobWork:
    require_on()
    try:
        oil = positive_milli(data.get("oil_milli"), "Oil quantity")
        cake = positive_milli(data.get("cake_milli", 0), "Cake quantity", allow_zero=True)
    except RuleError as exc:
        raise _rule(exc) from None
    with transaction.atomic():
        row = _locked(j)
        if row.state != "received":
            raise OilError("BAD_STATE", "Only seed that has been received and not yet pressed can be pressed.", 409)
        row.oil_milli, row.cake_milli, row.state, row.pressed_at = oil, cake, "pressed", timezone.now()
        row.save(update_fields=["oil_milli", "cake_milli", "state", "pressed_at"])
    conf.audit("oilmill.job_pressed", actor=actor, target_type="job", target_id=row.id, detail={"oil_milli": oil, "cake_milli": cake}, ip=ip)
    return get_job(row.pk)


def deliver_job(actor, j: JobWork, data: dict, ip: str = "") -> JobWork:
    require_on()
    try:
        ref = clean_text(data.get("bill_ref", ""), "Bill number", maxlen=40)
    except RuleError as exc:
        raise _rule(exc) from None
    with transaction.atomic():
        row = _locked(j)
        if row.state != "pressed":
            raise OilError("BAD_STATE", "Only pressed jobs can be handed over.", 409)
        row.state, row.delivered_at, row.bill_ref = "delivered", timezone.now(), ref
        row.save(update_fields=["state", "delivered_at", "bill_ref"])
    conf.audit("oilmill.job_delivered", actor=actor, target_type="job", target_id=row.id, detail={"bill_ref": ref}, ip=ip)
    return get_job(row.pk)


def cancel_job(actor, j: JobWork, ip: str = "") -> JobWork:
    require_on()
    with transaction.atomic():
        row = _locked(j)
        if row.state in ("delivered", "cancelled"):
            raise OilError("BAD_STATE", "A job that is handed over or already cancelled cannot be cancelled.", 409)
        row.state = "cancelled"
        row.save(update_fields=["state"])
    conf.audit("oilmill.job_cancelled", actor=actor, target_type="job", target_id=row.id, detail={"number": row.number}, ip=ip)
    return get_job(row.pk)
