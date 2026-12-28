"""Oil mill: settings and pressing batches. Stock changes go through the catalog's own adjust_stock, so every move leaves a stock row."""
import datetime

from django.db import transaction
from django.utils import timezone

from dsp_catalog.core import RuleError as CatalogRuleError, format_qty
from dsp_catalog.django_app import service as catalog
from dsp_catalog.django_app.models import Product

from ..core import RuleError, batch_number, clean_text, figures, paise, positive_milli
from . import conf
from .models import Batch, Counter, Setting

DEFAULTS = {"enabled": "0", "loose_sale": "0"}   # every feature starts off


class OilError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _rule(exc: RuleError) -> OilError:
    return OilError(exc.code, exc.message)


def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    allowed = conf.feature_allowed()
    on = m["enabled"] == "1" and allowed
    return {"allowed": allowed, "enabled": on, "loose_sale": on and m["loose_sale"] == "1"}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    if not conf.feature_allowed():
        raise OilError("FEATURE_LOCKED", "The oil mill is not included in your plan.", 403)
    before, put = get_settings(), {}
    for key in ("enabled", "loose_sale"):
        if key in data:
            if not isinstance(data[key], bool):
                raise OilError("BAD_VALUE", "On or off.")
            put[key] = "1" if data[key] else "0"
    for k, v in put.items():
        Setting.objects.update_or_create(key=k, defaults={"value": v})
    after = get_settings()
    if after != before:
        conf.audit("oilmill.settings_changed", actor=actor, target_type="oilmill", detail={"before": before, "after": after}, ip=ip)
    return after


def require_on() -> None:
    s = get_settings()
    if not s["allowed"]:
        raise OilError("FEATURE_LOCKED", "The oil mill is not included in your plan.", 403)
    if not s["enabled"]:
        raise OilError("OFF", "The oil mill is switched off in its settings.", 409)


def require_loose_sale() -> None:
    """Loose sale is the owner's choice: the server refuses it while the switch is off."""
    require_on()
    if not get_settings()["loose_sale"]:
        raise OilError("LOOSE_OFF", "Loose oil sale is switched off.", 409)


def _product(value, what: str) -> Product:
    try:
        return Product.objects.get(pk=value)
    except (Product.DoesNotExist, ValueError, TypeError, Exception):
        raise OilError("BAD_PRODUCT", f"Choose the {what}.") from None


def next_number(oil: Product, day: datetime.date | None = None) -> str:
    day = day or timezone.localdate()
    with transaction.atomic():
        c, _ = Counter.objects.select_for_update().get_or_create(day=day)
        c.last += 1
        c.save(update_fields=["last"])
    return batch_number(oil.name, day, c.last)


def batch_dict(b: Batch) -> dict:
    f = figures(b.seed_milli, b.seed_cost_paise, b.oil_milli, b.cake_milli, b.cake_rate_paise)
    return {"id": str(b.id), "number": b.number, "state": b.state, "vendor_name": b.vendor_name, "note": b.note,
            "seed": {"id": str(b.seed_product_id), "name": b.seed_product.name}, "oil": {"id": str(b.oil_product_id), "name": b.oil_product.name, "unit": b.oil_product.unit},
            "cake": {"id": str(b.cake_product_id), "name": b.cake_product.name} if b.cake_product_id else None,
            "seed_milli": b.seed_milli, "seed_cost_paise": b.seed_cost_paise, "oil_milli": b.oil_milli, "cake_milli": b.cake_milli,
            "cake_rate_paise": b.cake_rate_paise, **f, "by": b.actor_name, "at": b.created_at.isoformat(),
            "cancelled_at": b.cancelled_at.isoformat() if b.cancelled_at else None}


def list_batches(*, state: str = "", q: str = "", limit: int = 50, offset: int = 0) -> dict:
    qs = Batch.objects.select_related("seed_product", "oil_product", "cake_product")
    if state in ("active", "cancelled"):
        qs = qs.filter(state=state)
    if q.strip():
        qs = qs.filter(number__icontains=q.strip()) | qs.filter(oil_product__name__icontains=q.strip()) | qs.filter(vendor_name__icontains=q.strip())
    total = qs.count()
    return {"total": total, "items": [batch_dict(b) for b in qs.order_by("-created_at")[offset:offset + limit]]}


def get_batch(pk) -> Batch | None:
    try:
        return Batch.objects.select_related("seed_product", "oil_product", "cake_product").get(pk=pk)
    except (Batch.DoesNotExist, ValueError):
        return None


def _move(actor, product: Product, milli: int, reason: str, note: str, ip: str) -> None:
    try:
        catalog.adjust_stock(actor, product, ("" if milli >= 0 else "-") + format_qty(abs(milli)), reason, note, ip)
    except catalog.CatalogError as exc:
        raise OilError(exc.code, f"{product.name}: {exc.message}", exc.status) from None
    except CatalogRuleError as exc:
        raise OilError(exc.code, exc.message) from None


def create_batch(actor, data: dict, ip: str = "") -> Batch:
    require_on()
    try:
        seed_milli = positive_milli(data.get("seed_milli"), "Seed quantity")
        oil_milli = positive_milli(data.get("oil_milli"), "Oil quantity")
        cake_milli = positive_milli(data.get("cake_milli", 0), "Cake quantity", allow_zero=True)
        cost = paise(data.get("seed_cost_paise"), "Seed cost")
        rate = paise(data.get("cake_rate_paise", 0), "Cake rate")
        vendor = clean_text(data.get("vendor_name", ""), "Vendor", maxlen=120)
        note = clean_text(data.get("note", ""), "Note", maxlen=200)
    except RuleError as exc:
        raise _rule(exc) from None
    seed, oil = _product(data.get("seed_product_id"), "seed"), _product(data.get("oil_product_id"), "oil")
    cake = _product(data.get("cake_product_id"), "cake product") if cake_milli else None
    if seed.pk == oil.pk or (cake and cake.pk in (seed.pk, oil.pk)):
        raise OilError("SAME_PRODUCT", "Seed, oil and cake must be three different products.")
    if cake_milli + oil_milli > seed_milli * 2 and oil.unit == "kg":
        raise OilError("BAD_YIELD", "Oil and cake together are far more than the seed. Check the quantities.")
    f = figures(seed_milli, cost, oil_milli, cake_milli, rate)
    with transaction.atomic():
        number = next_number(oil)
        b = Batch.objects.create(number=number, seed_product=seed, oil_product=oil, cake_product=cake, vendor_name=vendor, seed_milli=seed_milli,
                                 seed_cost_paise=cost, oil_milli=oil_milli, cake_milli=cake_milli, cake_rate_paise=rate, oil_unit_paise=f["oil_unit_paise"],
                                 note=note, actor_name=getattr(actor, "email", ""))
        _move(actor, seed, -seed_milli, "production", f"{number} seed used", ip)
        _move(actor, oil, oil_milli, "production", f"{number} oil pressed", ip)
        if cake:
            _move(actor, cake, cake_milli, "production", f"{number} cake", ip)
        if f["oil_unit_paise"]:
            Product.objects.filter(pk=oil.pk).update(cost_paise=f["oil_unit_paise"])   # the shop's latest cost of this oil
    conf.audit("oilmill.batch_created", actor=actor, target_type="batch", target_id=b.id,
               detail={"number": number, "seed_milli": seed_milli, "oil_milli": oil_milli, "cake_milli": cake_milli}, ip=ip)
    return get_batch(b.pk)


def cancel_batch(actor, b: Batch, ip: str = "") -> Batch:
    """Undo the stock of a wrong batch. The row stays, marked cancelled."""
    require_on()
    if b.state == "cancelled":
        raise OilError("ALREADY_CANCELLED", "This batch is already cancelled.", 409)
    with transaction.atomic():
        fresh = Batch.objects.select_for_update().get(pk=b.pk)
        if fresh.state == "cancelled":
            raise OilError("ALREADY_CANCELLED", "This batch is already cancelled.", 409)
        _move(actor, fresh.oil_product, -fresh.oil_milli, "correction", f"{fresh.number} cancelled", ip)
        if fresh.cake_product_id and fresh.cake_milli:
            _move(actor, fresh.cake_product, -fresh.cake_milli, "correction", f"{fresh.number} cancelled", ip)
        _move(actor, fresh.seed_product, fresh.seed_milli, "correction", f"{fresh.number} cancelled", ip)
        fresh.state, fresh.cancelled_at = "cancelled", timezone.now()
        fresh.save(update_fields=["state", "cancelled_at"])
    conf.audit("oilmill.batch_cancelled", actor=actor, target_type="batch", target_id=fresh.id, detail={"number": fresh.number}, ip=ip)
    return get_batch(fresh.pk)
