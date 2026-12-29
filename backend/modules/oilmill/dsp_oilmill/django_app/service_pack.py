"""Packing materials, pack sizes (variants) and filling. Bulk oil and pack stock move through the catalog; bottle stock has its own ledger."""
from django.db import transaction
from django.utils import timezone

from dsp_catalog.django_app.models import Product

from ..core import RuleError, clean_text, pack_cost, paise, positive_milli, suggested_price, whole
from . import conf
from .models import Batch, Counter, Fill, Material, MaterialMove, Variant
from .service import OilError, _move, _product, _rule, require_on

KINDS = ("bottle", "can", "other")


def _guard(fn):
    def run(*a, **k):
        try:
            return fn(*a, **k)
        except RuleError as exc:
            raise _rule(exc) from None
    run.__name__ = fn.__name__
    return run


# ---- materials ----
def material_dict(m: Material) -> dict:
    return {"id": str(m.id), "name": m.name, "kind": m.kind, "size_label": m.size_label, "maker": m.maker, "stock": m.stock, "alert_at": m.alert_at,
            "unit_cost_paise": m.unit_cost_paise, "low": m.is_active and m.stock <= m.alert_at, "is_active": m.is_active}


def list_materials(*, q: str = "", low: bool = False, hidden: bool = False) -> list[dict]:
    qs = Material.objects.filter(is_active=not hidden)
    if q.strip():
        qs = qs.filter(name__icontains=q.strip()) | qs.filter(maker__icontains=q.strip())
    out = [material_dict(m) for m in qs.order_by("name")]
    return [m for m in out if m["low"]] if low else out


def get_material(pk) -> Material | None:
    try:
        return Material.objects.get(pk=pk)
    except (Material.DoesNotExist, ValueError):
        return None


@_guard
def _fields(data: dict, *, creating: bool) -> dict:
    out = {}
    if creating or "name" in data:
        out["name"] = clean_text(data.get("name"), "Name", maxlen=120, required=True)
    if "kind" in data:
        if data["kind"] not in KINDS:
            raise OilError("BAD_KIND", "Kind is bottle, can or other.")
        out["kind"] = data["kind"]
    for k, what, mx in (("size_label", "Size", 30), ("maker", "Maker", 120)):
        if k in data:
            out[k] = clean_text(data[k], what, maxlen=mx)
    if "alert_at" in data:
        out["alert_at"] = whole(data["alert_at"], "Alert level", allow_zero=True)
    if "unit_cost_paise" in data:
        out["unit_cost_paise"] = paise(data["unit_cost_paise"], "Cost of one piece")
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise OilError("BAD_VALUE", "On or off.")
        out["is_active"] = data["is_active"]
    return out


def create_material(actor, data: dict, ip: str = "") -> Material:
    require_on()
    f = _fields(data, creating=True)
    f.pop("is_active", None)
    m = Material.objects.create(**f)
    conf.audit("oilmill.material_created", actor=actor, target_type="material", target_id=m.id, detail={"name": m.name}, ip=ip)
    return m


def update_material(actor, m: Material, data: dict, ip: str = "") -> Material:
    require_on()
    for k, v in _fields(data, creating=False).items():
        setattr(m, k, v)
    m.save()
    conf.audit("oilmill.material_updated", actor=actor, target_type="material", target_id=m.id, detail={"keys": sorted(data)}, ip=ip)
    return m


def _stock(m: Material, delta: int, reason: str, note: str, actor) -> None:
    """Change a material's stock under a row lock; never below zero."""
    row = Material.objects.select_for_update().get(pk=m.pk)
    if row.stock + delta < 0:
        raise OilError("WOULD_GO_NEGATIVE", f"Only {row.stock} of {row.name} in stock.", 409)
    row.stock += delta
    row.save(update_fields=["stock"])
    MaterialMove.objects.create(material=row, delta=delta, reason=reason, note=note, after=row.stock, actor_name=getattr(actor, "email", ""))
    m.stock = row.stock


def receive_material(actor, m: Material, data: dict, ip: str = "") -> Material:
    require_on()
    try:
        qty = whole(data.get("qty"), "Quantity")
        cost = paise(data["unit_cost_paise"], "Cost of one piece") if data.get("unit_cost_paise") is not None else None
        note = clean_text(data.get("note", ""), "Note", maxlen=200)
    except RuleError as exc:
        raise _rule(exc) from None
    with transaction.atomic():
        _stock(m, qty, "bought", note, actor)
        if cost is not None:
            Material.objects.filter(pk=m.pk).update(unit_cost_paise=cost)
    conf.audit("oilmill.material_received", actor=actor, target_type="material", target_id=m.id, detail={"qty": qty}, ip=ip)
    return get_material(m.pk)


def adjust_material(actor, m: Material, data: dict, ip: str = "") -> Material:
    require_on()
    d = data.get("delta")
    if isinstance(d, bool) or not isinstance(d, int) or d == 0:
        raise OilError("BAD_COUNT", "Enter the change as a whole number, not zero.")
    try:
        note = clean_text(data.get("note", ""), "Note", maxlen=200, required=True)
    except RuleError as exc:
        raise _rule(exc) from None
    with transaction.atomic():
        _stock(m, d, "adjusted", note, actor)
    conf.audit("oilmill.material_adjusted", actor=actor, target_type="material", target_id=m.id, detail={"delta": d, "note": note}, ip=ip)
    return get_material(m.pk)


def material_moves(m: Material, limit: int = 50) -> list[dict]:
    return [{"id": str(x.id), "delta": x.delta, "reason": x.reason, "note": x.note, "after": x.after, "by": x.actor_name, "at": x.created_at.isoformat()}
            for x in m.moves.all()[:limit]]


# ---- variants ----
def variant_dict(v: Variant) -> dict:
    mat = v.material
    base = pack_cost(v.oil_product.cost_paise or 0, v.size_milli, mat.unit_cost_paise if mat else 0, v.packing_paise, v.labour_paise, v.electricity_paise, v.other_paise)
    return {"id": str(v.id), "label": v.label, "oil": {"id": str(v.oil_product_id), "name": v.oil_product.name, "unit": v.oil_product.unit},
            "pack": {"id": str(v.pack_product_id), "name": v.pack_product.name, "price_paise": v.pack_product.price_paise, "stock_milli": v.pack_product.stock_milli},
            "material": {"id": str(mat.id), "name": mat.name} if mat else None, "size_milli": v.size_milli, "packing_paise": v.packing_paise,
            "labour_paise": v.labour_paise, "electricity_paise": v.electricity_paise, "other_paise": v.other_paise, "margin_bp": v.margin_bp,
            "cost_paise": base["cost_paise"], "suggested_paise": suggested_price(base["cost_paise"], v.margin_bp), "is_active": v.is_active}


def list_variants(hidden: bool = False) -> list[dict]:
    return [variant_dict(v) for v in Variant.objects.filter(is_active=not hidden).select_related("oil_product", "pack_product", "material")]


def get_variant(pk) -> Variant | None:
    try:
        return Variant.objects.select_related("oil_product", "pack_product", "material").get(pk=pk)
    except (Variant.DoesNotExist, ValueError):
        return None


@_guard
def _variant_fields(data: dict, creating: bool) -> dict:
    out = {}
    if creating or "label" in data:
        out["label"] = clean_text(data.get("label"), "Label", maxlen=60, required=True)
    if creating or "size_milli" in data:
        out["size_milli"] = positive_milli(data.get("size_milli"), "Oil in one pack")
    for k, what in (("packing_paise", "Packing"), ("labour_paise", "Labour"), ("electricity_paise", "Electricity"), ("other_paise", "Other")):
        if k in data:
            out[k] = paise(data[k], what)
    if "margin_bp" in data:
        mb = data["margin_bp"]
        if isinstance(mb, bool) or not isinstance(mb, int) or not 0 <= mb <= 100000:
            raise OilError("BAD_MARGIN", "Margin is a whole number of basis points, 0 to 100000.")
        out["margin_bp"] = mb
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise OilError("BAD_VALUE", "On or off.")
        out["is_active"] = data["is_active"]
    return out


def create_variant(actor, data: dict, ip: str = "") -> Variant:
    require_on()
    f = _variant_fields(data, True)
    f.pop("is_active", None)
    oil, pack = _product(data.get("oil_product_id"), "bulk oil"), _product(data.get("pack_product_id"), "pack product")
    if oil.pk == pack.pk:
        raise OilError("SAME_PRODUCT", "The pack must be a different product from the bulk oil.")
    mat = None
    if data.get("material_id"):
        mat = get_material(data["material_id"])
        if mat is None:
            raise OilError("BAD_MATERIAL", "Choose the bottle or can.")
    if Variant.objects.filter(pack_product=pack, is_active=True).exists():
        raise OilError("DUPLICATE", "That pack product already has a pack size. Edit it instead.", 409)
    v = Variant.objects.create(oil_product=oil, pack_product=pack, material=mat, **f)
    conf.audit("oilmill.variant_created", actor=actor, target_type="variant", target_id=v.id, detail={"label": v.label}, ip=ip)
    return get_variant(v.pk)


def update_variant(actor, v: Variant, data: dict, ip: str = "") -> Variant:
    require_on()
    for k, val in _variant_fields(data, False).items():
        setattr(v, k, val)
    if "material_id" in data:
        v.material = None if not data["material_id"] else get_material(data["material_id"])
        if data["material_id"] and v.material is None:
            raise OilError("BAD_MATERIAL", "Choose the bottle or can.")
    v.save()
    conf.audit("oilmill.variant_updated", actor=actor, target_type="variant", target_id=v.id, detail={"keys": sorted(data)}, ip=ip)
    return get_variant(v.pk)


# ---- fills ----
def fill_dict(f: Fill) -> dict:
    return {"id": str(f.id), "number": f.number, "state": f.state, "variant": {"id": str(f.variant_id), "label": f.variant.label},
            "batch": f.batch.number if f.batch_id else None, "packs": f.packs, "bulk_milli": f.bulk_milli, "oil_unit_paise": f.oil_unit_paise,
            "pack_cost_paise": f.pack_cost_paise, "by": f.actor_name, "at": f.created_at.isoformat()}


def list_fills(limit: int = 50, offset: int = 0) -> dict:
    qs = Fill.objects.select_related("variant", "batch")
    return {"total": qs.count(), "items": [fill_dict(f) for f in qs[offset:offset + limit]]}


def get_fill(pk) -> Fill | None:
    try:
        return Fill.objects.select_related("variant", "batch").get(pk=pk)
    except (Fill.DoesNotExist, ValueError):
        return None


def create_fill(actor, data: dict, ip: str = "") -> Fill:
    require_on()
    try:
        packs = whole(data.get("packs"), "Number of packs")
    except RuleError as exc:
        raise _rule(exc) from None
    v = get_variant(data.get("variant_id"))
    if v is None or not v.is_active:
        raise OilError("BAD_VARIANT", "Choose the pack size.")
    batch = None
    if data.get("batch_id"):
        try:
            batch = Batch.objects.get(pk=data["batch_id"], state="active")
        except (Batch.DoesNotExist, ValueError):
            raise OilError("BAD_BATCH", "Choose an active batch.") from None
        if batch.oil_product_id != v.oil_product_id:
            raise OilError("BATCH_MISMATCH", "That batch made a different oil.")
    unit = batch.oil_unit_paise if batch else (v.oil_product.cost_paise or 0)
    mat = v.material
    cost = pack_cost(unit, v.size_milli, mat.unit_cost_paise if mat else 0, v.packing_paise, v.labour_paise, v.electricity_paise, v.other_paise)["cost_paise"]
    bulk = packs * v.size_milli
    with transaction.atomic():
        day = timezone.localdate()
        c, _ = Counter.objects.select_for_update().get_or_create(day=day)    # shares the day counter with batches; numbers stay unique
        c.last += 1
        c.save(update_fields=["last"])
        number = f"FL-{day:%d%m%y}-{c.last:03d}"
        f = Fill.objects.create(number=number, variant=v, batch=batch, packs=packs, bulk_milli=bulk, oil_unit_paise=unit, pack_cost_paise=cost,
                                actor_name=getattr(actor, "email", ""))
        _move(actor, v.oil_product, -bulk, "production", f"{number} filled", ip)
        _move(actor, v.pack_product, packs * 1000, "production", f"{number} packs", ip)
        if mat:
            _stock(mat, -packs, "filled", number, actor)
        Product.objects.filter(pk=v.pack_product_id).update(cost_paise=cost)
    conf.audit("oilmill.fill_created", actor=actor, target_type="fill", target_id=f.id, detail={"number": number, "packs": packs}, ip=ip)
    return get_fill(f.pk)


def cancel_fill(actor, f: Fill, ip: str = "") -> Fill:
    require_on()
    with transaction.atomic():
        row = Fill.objects.select_for_update().get(pk=f.pk)
        if row.state == "cancelled":
            raise OilError("ALREADY_CANCELLED", "This filling is already cancelled.", 409)
        v = get_variant(row.variant_id)
        _move(actor, v.pack_product, -row.packs * 1000, "correction", f"{row.number} cancelled", ip)
        _move(actor, v.oil_product, row.bulk_milli, "correction", f"{row.number} cancelled", ip)
        if v.material:
            _stock(v.material, row.packs, "unfilled", row.number, actor)
        row.state, row.cancelled_at = "cancelled", timezone.now()
        row.save(update_fields=["state", "cancelled_at"])
    conf.audit("oilmill.fill_cancelled", actor=actor, target_type="fill", target_id=row.id, detail={"number": row.number}, ip=ip)
    return get_fill(row.pk)
