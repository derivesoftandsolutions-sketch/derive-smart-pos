"""Board price, loose oil sale (owner's switch) and the oil mill's reports."""
import datetime

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from dsp_catalog.django_app.models import Product

from ..core import RuleError, loose_quantity, paise, pack_cost
from . import conf
from .models import Batch, BoardPrice, Fill, JobWork, Variant
from .service import OilError, _product, _rule, require_loose_sale, require_on


def _current() -> dict:
    out = {}
    for b in BoardPrice.objects.select_related("product").order_by("created_at"):   # the last row per product wins
        out[b.product_id] = b
    return out


def board_dict(b: BoardPrice, previous: BoardPrice | None = None) -> dict:
    return {"product": {"id": str(b.product_id), "name": b.product.name, "unit": b.product.unit, "stock_milli": b.product.stock_milli}, "price_paise": b.price_paise,
            "previous_paise": previous.price_paise if previous else None, "at": b.created_at.isoformat(), "by": b.actor_name}


def list_board() -> list[dict]:
    rows = []
    for pid, b in _current().items():
        prev = BoardPrice.objects.filter(product_id=pid, created_at__lt=b.created_at).order_by("-created_at").first()
        rows.append(board_dict(b, prev))
    return sorted(rows, key=lambda r: r["product"]["name"])


def board_history(product_id, limit: int = 60) -> list[dict]:
    return [{"price_paise": b.price_paise, "at": b.created_at.isoformat(), "by": b.actor_name} for b in BoardPrice.objects.filter(product_id=product_id)[:limit]]


def set_board_price(actor, data: dict, ip: str = "") -> dict:
    """Record today's rate. The bulk oil product's own selling price follows it, so the till and loose sales use the same rate."""
    require_on()
    try:
        price = paise(data.get("price_paise"), "Price")
    except RuleError as exc:
        raise _rule(exc) from None
    if price <= 0:
        raise OilError("BAD_AMOUNT", "The price must be more than zero.")
    p = _product(data.get("product_id"), "oil")
    cur = _current().get(p.pk)
    if cur and cur.price_paise == price:
        return board_dict(cur)
    with transaction.atomic():
        b = BoardPrice.objects.create(product=p, price_paise=price, actor_name=getattr(actor, "email", ""))
        Product.objects.filter(pk=p.pk).update(price_paise=price)
    conf.audit("oilmill.board_price", actor=actor, target_type="product", target_id=p.pk, detail={"price_paise": price, "was": cur.price_paise if cur else None}, ip=ip)
    return board_dict(BoardPrice.objects.select_related("product").get(pk=b.pk), cur)


def loose_quote(data: dict) -> dict:
    """The till asks how much oil a quantity or an amount means. Refused while the owner's loose-sale switch is off."""
    require_loose_sale()
    p = _product(data.get("product_id"), "oil")
    cur = _current().get(p.pk)
    if cur is None:
        raise OilError("NO_BOARD_PRICE", f"Set today's board price of {p.name} first.", 409)
    try:
        q = loose_quantity(cur.price_paise, qty_milli=data.get("qty_milli"), amount_paise=data.get("amount_paise"))
    except RuleError as exc:
        raise _rule(exc) from None
    if p.track_stock and q["qty_milli"] > p.stock_milli:
        raise OilError("LOW_STOCK", f"Only {p.stock_milli / 1000:g} {p.unit} of {p.name} in stock.", 409)
    return {"product_id": str(p.pk), "price_paise": cur.price_paise, **q}


def report(day_from: datetime.date, day_to: datetime.date) -> dict:
    require_on()
    start = timezone.make_aware(datetime.datetime.combine(day_from, datetime.time.min))
    end = timezone.make_aware(datetime.datetime.combine(day_to + datetime.timedelta(days=1), datetime.time.min))
    bs = Batch.objects.filter(state="active", created_at__gte=start, created_at__lt=end).select_related("oil_product", "seed_product")
    tot = bs.aggregate(n=Count("id"), seed=Sum("seed_milli"), oil=Sum("oil_milli"), cake=Sum("cake_milli"), cost=Sum("seed_cost_paise"))
    batches = [{"number": b.number, "oil": b.oil_product.name, "seed_milli": b.seed_milli, "oil_milli": b.oil_milli, "cake_milli": b.cake_milli,
                "yield_bp": b.oil_milli * 10000 // b.seed_milli, "oil_unit_paise": b.oil_unit_paise, "at": b.created_at.isoformat()} for b in bs.order_by("-created_at")[:100]]
    js = JobWork.objects.filter(created_at__gte=start, created_at__lt=end).exclude(state="cancelled")
    jt = js.aggregate(n=Count("id"), seed=Sum("seed_milli"), charge=Sum("charge_paise"))
    done = js.filter(state="delivered").aggregate(charge=Sum("charge_paise"), n=Count("id"))
    fills = Fill.objects.filter(state="active", created_at__gte=start, created_at__lt=end).values("variant_id").annotate(packs=Sum("packs"))
    packs = {str(f["variant_id"]): f["packs"] for f in fills}
    variants = []
    for v in Variant.objects.filter(is_active=True).select_related("oil_product", "pack_product", "material"):
        cost = pack_cost(v.oil_product.cost_paise or 0, v.size_milli, v.material.unit_cost_paise if v.material else 0, v.packing_paise, v.labour_paise, v.electricity_paise, v.other_paise)["cost_paise"]
        price = v.pack_product.price_paise
        variants.append({"label": v.label, "oil": v.oil_product.name, "price_paise": price, "cost_paise": cost, "margin_paise": price - cost,
                         "margin_bp": (price - cost) * 10000 // price if price else 0, "packs_filled": packs.get(str(v.pk), 0)})
    return {"from": day_from.isoformat(), "to": day_to.isoformat(),
            "pressing": {"batches": tot["n"] or 0, "seed_milli": tot["seed"] or 0, "oil_milli": tot["oil"] or 0, "cake_milli": tot["cake"] or 0, "seed_cost_paise": tot["cost"] or 0,
                         "yield_bp": (tot["oil"] or 0) * 10000 // tot["seed"] if tot["seed"] else 0, "items": batches},
            "job_work": {"jobs": jt["n"] or 0, "seed_milli": jt["seed"] or 0, "charge_paise": jt["charge"] or 0, "collected_jobs": done["n"] or 0, "collected_paise": done["charge"] or 0},
            "packs": variants}
