"""Offers, coupons and the cashier's discount limit. `evaluate` is what the billing screen and the sales module both ask."""
import uuid
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from ..core import (COUPON_KINDS, GIFT_SCOPES, GIFT_TRIGGERS, KINDS, SCOPES, RuleError, clean_stock, gift_qty, clean_bp, clean_code, clean_count, clean_date, clean_ids, clean_name, clean_paise, coupon_amount,
                    evaluate_lines, round_div, running, status_of)
from . import conf
from .models import Coupon, CouponUse, Gift, GiftGiven, Offer, Setting


class OffersError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except RuleError as exc:
        raise OffersError(exc.code, exc.message) from None


def valid_id(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


def _rupees(paise: int) -> str:
    return f"₹{paise // 100:,}.{paise % 100:02d}"


def scope_names(scope: str, ids: list) -> dict:
    """{id: name} of the products or categories an offer or gift is for, so the form can show names when it is opened again."""
    from dsp_catalog.django_app.models import Category, Product
    good = [i for i in ids if valid_id(i)]
    model = Category if scope == "category" else Product if scope == "product" else None
    return {str(r.pk): r.name for r in model.objects.filter(pk__in=good)} if model and good else {}


def _day(d):
    return d.isoformat() if d else None


# ---- offers ----
def offer_dict(o: Offer, today=None) -> dict:
    today = today or timezone.localdate()
    return {"id": str(o.id), "name": o.name, "kind": o.kind, "percent_bp": o.percent_bp, "amount_paise": o.amount_paise, "buy_qty": o.buy_qty, "free_qty": o.free_qty,
            "scope": o.scope, "scope_ids": o.scope_ids, "scope_names": scope_names(o.scope, o.scope_ids), "starts_on": _day(o.starts_on), "ends_on": _day(o.ends_on), "is_active": o.is_active,
            "status": status_of(o.is_active, o.starts_on, o.ends_on, today)}


def _dates(data: dict, current, what: str) -> dict:
    out = {}
    for k in ("starts_on", "ends_on"):
        out[k] = _wrap(clean_date, data[k], "The start date" if k == "starts_on" else "The end date") if k in data else getattr(current, k, None)
    if out["starts_on"] and out["ends_on"] and out["ends_on"] < out["starts_on"]:
        raise OffersError("BAD_DATES", f"The {what} cannot end before it starts.")
    return out


def _offer_fields(data: dict, current: Offer | None) -> dict:
    kind = data.get("kind", current.kind if current else None)
    if kind not in KINDS:
        raise OffersError("BAD_KIND", "Choose the offer type: percent off, rupees off, or buy X get Y free.")
    out = {"kind": kind}
    out["name"] = _wrap(clean_name, data["name"]) if "name" in data or current is None else current.name
    out.update(_dates(data, current, "offer"))
    out.update(percent_bp=0, amount_paise=0, buy_qty=0, free_qty=0)
    if kind == "percent":
        out["percent_bp"] = _wrap(clean_bp, data.get("percent", None) if "percent" in data else (current.percent_bp / 100 if current and current.kind == "percent" else None), "Percent off")
    elif kind == "amount":
        out["amount_paise"] = _wrap(clean_paise, data["amount_paise"] if "amount_paise" in data else (current.amount_paise if current and current.kind == "amount" else None), "Rupees off each unit")
    else:
        out["buy_qty"] = _wrap(clean_count, data["buy_qty"] if "buy_qty" in data else (current.buy_qty if current and current.kind == "bxgy" else None), "Buy quantity")
        out["free_qty"] = _wrap(clean_count, data["free_qty"] if "free_qty" in data else (current.free_qty if current and current.kind == "bxgy" else None), "Free quantity")
    scope = data.get("scope", current.scope if current else "all")
    if scope not in SCOPES:
        raise OffersError("BAD_SCOPE", "Choose what the offer applies to.")
    out["scope"] = scope
    out["scope_ids"] = [] if scope == "all" else _wrap(clean_ids, data["scope_ids"] if "scope_ids" in data else (current.scope_ids if current else None))
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise OffersError("BAD_VALUE", "Switch on or off: true or false.")
        out["is_active"] = data["is_active"]
    return out


def list_offers() -> list[Offer]:
    return list(Offer.objects.all())


def get_offer(pk) -> Offer | None:
    return Offer.objects.filter(pk=pk).first() if valid_id(pk) else None


def create_offer(actor, data: dict, ip: str = "") -> Offer:
    o = Offer.objects.create(**_offer_fields(data, None))
    conf.audit("offer.created", actor=actor, target_type="offer", target_id=o.id, detail={"name": o.name, "kind": o.kind}, ip=ip)
    return o


def update_offer(actor, o: Offer, data: dict, ip: str = "") -> Offer:
    for k, v in _offer_fields(data, o).items():
        setattr(o, k, v)
    o.save()
    conf.audit("offer.updated", actor=actor, target_type="offer", target_id=o.id, detail={"name": o.name, "active": o.is_active}, ip=ip)
    return o


# ---- coupons ----
def coupon_dict(c: Coupon, today=None) -> dict:
    today = today or timezone.localdate()
    used = c.uses.filter(released=False).count()
    return {"id": str(c.id), "code": c.code, "kind": c.kind, "percent_bp": c.percent_bp, "amount_paise": c.amount_paise, "min_bill_paise": c.min_bill_paise,
            "max_discount_paise": c.max_discount_paise, "usage_limit": c.usage_limit, "auto": c.auto, "used": used, "starts_on": _day(c.starts_on), "ends_on": _day(c.ends_on),
            "is_active": c.is_active, "status": "used up" if c.usage_limit and used >= c.usage_limit and c.is_active else status_of(c.is_active, c.starts_on, c.ends_on, today)}


def _coupon_fields(data: dict, current: Coupon | None) -> dict:
    kind = data.get("kind", current.kind if current else None)
    if kind not in COUPON_KINDS:
        raise OffersError("BAD_KIND", "Choose the coupon type: percent off or rupees off.")
    out = {"kind": kind, "percent_bp": 0, "amount_paise": 0, "max_discount_paise": 0}
    out["code"] = _wrap(clean_code, data["code"]) if "code" in data or current is None else current.code
    out.update(_dates(data, current, "coupon"))
    if kind == "percent":
        out["percent_bp"] = _wrap(clean_bp, data["percent"] if "percent" in data else (current.percent_bp / 100 if current and current.kind == "percent" else None), "Percent off")
        cap = data["max_discount_paise"] if "max_discount_paise" in data else (current.max_discount_paise if current else 0)
        out["max_discount_paise"] = _wrap(clean_paise, cap, "Largest discount", allow_zero=True)
    else:
        out["amount_paise"] = _wrap(clean_paise, data["amount_paise"] if "amount_paise" in data else (current.amount_paise if current and current.kind == "amount" else None), "Rupees off")
    out["min_bill_paise"] = _wrap(clean_paise, data["min_bill_paise"] if "min_bill_paise" in data else (current.min_bill_paise if current else 0), "Smallest bill", allow_zero=True)
    out["usage_limit"] = _wrap(clean_paise, data["usage_limit"] if "usage_limit" in data else (current.usage_limit if current else 0), "Times it can be used", allow_zero=True)
    out["auto"] = data["auto"] if "auto" in data else (current.auto if current else False)
    if not isinstance(out["auto"], bool):
        raise OffersError("BAD_VALUE", "Automatic: true or false.")
    if out["auto"] and out["min_bill_paise"] <= 0:
        raise OffersError("BAD_MIN", "An automatic discount needs the bill amount that earns it.")
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise OffersError("BAD_VALUE", "Switch on or off: true or false.")
        out["is_active"] = data["is_active"]
    if Coupon.objects.filter(code=out["code"]).exclude(pk=getattr(current, "pk", None)).exists():
        raise OffersError("CODE_TAKEN", "That coupon code already exists.", 409)
    return out


def list_coupons() -> list[Coupon]:
    return list(Coupon.objects.all())


def get_coupon(pk) -> Coupon | None:
    return Coupon.objects.filter(pk=pk).first() if valid_id(pk) else None


def create_coupon(actor, data: dict, ip: str = "") -> Coupon:
    c = Coupon.objects.create(**_coupon_fields(data, None))
    conf.audit("coupon.created", actor=actor, target_type="coupon", target_id=c.id, detail={"code": c.code}, ip=ip)
    return c


def update_coupon(actor, c: Coupon, data: dict, ip: str = "") -> Coupon:
    for k, v in _coupon_fields(data, c).items():
        setattr(c, k, v)
    c.save()
    conf.audit("coupon.updated", actor=actor, target_type="coupon", target_id=c.id, detail={"code": c.code, "active": c.is_active}, ip=ip)
    return c


# ---- the cashier's own discount limit ----
def get_settings() -> dict:
    row = Setting.objects.filter(key="cashier_max_bp").first()
    bp = int(row.value) if row else 0
    return {"cashier_max_percent": f"{bp / 100:g}", "cashier_max_bp": bp}


def cashier_limit_bp() -> int:
    return get_settings()["cashier_max_bp"]


def update_settings(actor, data: dict, ip: str = "") -> dict:
    raw = data.get("cashier_max_percent")
    bp = 0 if raw in (None, "", 0, "0") else _wrap(clean_bp, raw, "The cashier's discount limit")
    Setting.objects.update_or_create(key="cashier_max_bp", defaults={"value": str(bp)})
    conf.audit("offers.settings", actor=actor, target_type="offers", target_id="settings", detail={"cashier_max_bp": bp}, ip=ip)
    return get_settings()


# ---- using them on a bill ----
def _offer_input(o: Offer) -> dict:
    return {"id": str(o.id), "name": o.name, "kind": o.kind, "percent_bp": o.percent_bp, "amount_paise": o.amount_paise, "buy_qty": o.buy_qty,
            "free_qty": o.free_qty, "scope": o.scope, "scope_ids": o.scope_ids}


def _coupon_problem(c: Coupon | None, subtotal: int, today) -> str:
    if c is None or not c.is_active:
        return "This coupon code is not valid."
    if c.starts_on and today < c.starts_on:
        return f"This coupon starts on {c.starts_on.isoformat()}."
    if c.ends_on and today > c.ends_on:
        return "This coupon has expired."
    if c.usage_limit and c.uses.filter(released=False).count() >= c.usage_limit:
        return "This coupon has been used up."
    if subtotal < c.min_bill_paise:
        return f"This coupon needs a bill of at least {_rupees(c.min_bill_paise)}."
    return ""


def evaluate(lines: list[dict], coupon_code: str = "", *, strict: bool = False, today=None) -> dict:
    """`lines`: [{product_id, category_id, qty_milli, price_paise}]. Returns the discount for each line (in the same order), which offers gave it,
    and the coupon's discount on the bill after the offers. A bad coupon is reported in `coupon_error`, or raised when `strict` (saving a bill)."""
    today = today or timezone.localdate()
    n = len(lines)
    res = {"line_discounts": [0] * n, "applied": [], "offers_paise": 0, "coupon": None, "coupon_error": "", "gifts": []}
    subtotal = sum(round_div(l["price_paise"] * l["qty_milli"], 1000) for l in lines)
    if conf.feature_allowed():
        offers = [_offer_input(o) for o in Offer.objects.filter(is_active=True) if running(o.starts_on, o.ends_on, today)]
        rows = [{**l, "gross_paise": round_div(l["price_paise"] * l["qty_milli"], 1000)} for l in lines]
        applied: dict[str, dict] = {}
        for i, (d, o) in enumerate(evaluate_lines(offers, rows)):
            res["line_discounts"][i] = d
            if o and d:
                applied.setdefault(o["id"], {"id": o["id"], "name": o["name"], "amount_paise": 0})["amount_paise"] += d
        res["applied"] = list(applied.values())
        res["offers_paise"] = sum(res["line_discounts"])
        res["gifts"] = _earned_gifts(lines, today, subtotal - res["offers_paise"])
        code = (coupon_code or "").strip().upper()
        if code:
            after = subtotal - res["offers_paise"]
            c = Coupon.objects.filter(code=code).first()
            problem = _coupon_problem(c, after, today)
            if problem:
                res["coupon_error"] = problem
                if strict:
                    raise OffersError("BAD_COUPON", problem, 409)
            else:
                d = coupon_amount({"kind": c.kind, "percent_bp": c.percent_bp, "amount_paise": c.amount_paise, "max_discount_paise": c.max_discount_paise}, after)
                res["coupon"] = {"code": c.code, "discount_paise": d}
        if not code:     # no code typed: the best automatic spend discount the bill has earned applies by itself
            best = None
            for c in Coupon.objects.filter(is_active=True, auto=True):
                if _coupon_problem(c, subtotal - res["offers_paise"], today):
                    continue
                d = coupon_amount({"kind": c.kind, "percent_bp": c.percent_bp, "amount_paise": c.amount_paise, "max_discount_paise": c.max_discount_paise}, subtotal - res["offers_paise"])
                if d > 0 and (best is None or d > best["discount_paise"]):
                    best = {"code": c.code, "discount_paise": d, "auto": True}
            res["coupon"] = best
    elif (coupon_code or "").strip():
        res["coupon_error"] = "Offers and coupons are not included in your plan."
        if strict:
            raise OffersError("FEATURE_LOCKED", res["coupon_error"], 403)
    return res


def redeem_coupon(code: str, invoice_id, discount_paise: int) -> None:
    """Record that a bill used the coupon. Locks the coupon row so two bills cannot both take the last use. Call inside the bill's transaction."""
    with transaction.atomic():
        c = Coupon.objects.select_for_update().filter(code=code.strip().upper()).first()
        problem = _coupon_problem(c, 10**12, timezone.localdate())
        if problem:
            raise OffersError("BAD_COUPON", problem, 409)
        CouponUse.objects.create(coupon=c, invoice_id=invoice_id, discount_paise=discount_paise)


def release_coupon(invoice_id) -> None:
    """The bill was cancelled: the coupon can be used again."""
    CouponUse.objects.filter(invoice_id=invoice_id, released=False).update(released=True)


# ---- gifts ----
MEDIA_DIR = "gifts"


def _media() -> Path:
    from dsp_catalog.django_app import conf as catalog_conf      # the pictures live beside the product pictures
    return catalog_conf.media_root()


def gift_dict(g: Gift, today=None) -> dict:
    today = today or timezone.localdate()
    pic = bool(g.image_path)
    return {"id": str(g.id), "name": g.name, "scope": g.scope, "scope_ids": g.scope_ids, "scope_names": scope_names(g.scope, g.scope_ids), "buy_qty": g.buy_qty, "trigger": g.trigger, "min_bill_paise": g.min_bill_paise, "worth_paise": g.worth_paise, "stock": g.stock, "starts_on": _day(g.starts_on),
            "ends_on": _day(g.ends_on), "is_active": g.is_active, "status": "out of stock" if g.stock == 0 and g.is_active else status_of(g.is_active, g.starts_on, g.ends_on, today),
            "image_url": f"/api/offers/gift-images/{g.id}/file/?v={g.image_version}" if pic else None,
            "thumb_url": f"/api/offers/gift-images/{g.id}/thumb/?v={g.image_version}" if pic else None}


def _gift_fields(data: dict, current: Gift | None) -> dict:
    out = {"name": _wrap(clean_name, data["name"], "The gift name") if "name" in data or current is None else current.name}
    out.update(_dates(data, current, "gift"))
    trigger = data.get("trigger", current.trigger if current else "qty")
    if trigger not in GIFT_TRIGGERS:
        raise OffersError("BAD_TRIGGER", "Choose how the gift is earned: units bought, or the size of the bill.")
    out["trigger"] = trigger
    out["worth_paise"] = _wrap(clean_paise, data["worth_paise"] if "worth_paise" in data else (current.worth_paise if current else 0), "What the gift is worth", allow_zero=True)
    if trigger == "spend":
        out["min_bill_paise"] = _wrap(clean_paise, data["min_bill_paise"] if "min_bill_paise" in data else (current.min_bill_paise if current else None), "Bill amount that earns the gift")
        out.update({"scope": "product", "scope_ids": [], "buy_qty": 1})
    else:
        scope = data.get("scope", current.scope if current else "product")
        if scope not in GIFT_SCOPES:
            raise OffersError("BAD_SCOPE", "Choose the products or categories that earn this gift.")
        out["scope"] = scope
        out["scope_ids"] = _wrap(clean_ids, data["scope_ids"] if "scope_ids" in data else (current.scope_ids if current and current.trigger == "qty" else None))
        out["buy_qty"] = _wrap(clean_count, data["buy_qty"] if "buy_qty" in data else (current.buy_qty if current else 1), "Units to buy for one gift")
        out["min_bill_paise"] = 0
    out["stock"] = _wrap(clean_stock, data["stock"]) if "stock" in data else (current.stock if current else None)
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise OffersError("BAD_VALUE", "Switch on or off: true or false.")
        out["is_active"] = data["is_active"]
    return out


def list_gifts() -> list[Gift]:
    return list(Gift.objects.all())


def get_gift(pk) -> Gift | None:
    return Gift.objects.filter(pk=pk).first() if valid_id(pk) else None


def create_gift(actor, data: dict, ip: str = "") -> Gift:
    g = Gift.objects.create(**_gift_fields(data, None))
    conf.audit("gift.created", actor=actor, target_type="gift", target_id=g.id, detail={"name": g.name}, ip=ip)
    return g


def update_gift(actor, g: Gift, data: dict, ip: str = "") -> Gift:
    for k, v in _gift_fields(data, g).items():
        setattr(g, k, v)
    g.save()
    conf.audit("gift.updated", actor=actor, target_type="gift", target_id=g.id, detail={"name": g.name, "active": g.is_active}, ip=ip)
    return g


def _remove_files(*rels: str) -> None:
    for rel in rels:
        if rel:
            try:
                (_media() / rel).unlink(missing_ok=True)
            except OSError:
                conf.log.warning("could not remove %s", rel)


def delete_gift(actor, g: Gift, ip: str = "") -> None:
    """Really deletes the gift and its picture. Bills already given keep the gift's name."""
    paths, name, gid = (g.image_path, g.image_path.replace(".webp", "_t.webp")), g.name, g.id
    g.delete()
    _remove_files(*paths)
    conf.audit("gift.deleted", actor=actor, target_type="gift", target_id=gid, detail={"name": name}, ip=ip)


def set_gift_image(actor, g: Gift, upload, ip: str = "") -> Gift:
    from dsp_catalog.django_app import images
    try:
        full, thumb = images.process(upload)
    except images.ImageError as exc:
        raise OffersError(exc.code, exc.message, exc.status) from None
    token = uuid.uuid4().hex[:12]
    rel = f"{MEDIA_DIR}/{g.id}/{token}.webp"
    (_media() / rel).parent.mkdir(parents=True, exist_ok=True)
    (_media() / rel).write_bytes(full)
    (_media() / rel.replace(".webp", "_t.webp")).write_bytes(thumb)
    old = g.image_path
    g.image_path, g.image_version = rel, token
    g.save(update_fields=["image_path", "image_version"])
    _remove_files(old, old.replace(".webp", "_t.webp") if old else "")
    conf.audit("gift.image_set", actor=actor, target_type="gift", target_id=g.id, detail={"name": g.name}, ip=ip)
    return g


def remove_gift_image(actor, g: Gift, ip: str = "") -> Gift:
    old = g.image_path
    g.image_path = g.image_version = ""
    g.save(update_fields=["image_path", "image_version"])
    _remove_files(old, old.replace(".webp", "_t.webp") if old else "")
    conf.audit("gift.image_removed", actor=actor, target_type="gift", target_id=g.id, detail={"name": g.name}, ip=ip)
    return g


def gift_image_path(g: Gift, variant: str) -> Path | None:
    if not g.image_path:
        return None
    p = _media() / (g.image_path.replace(".webp", "_t.webp") if variant == "thumb" else g.image_path)
    return p if p.is_file() else None


def _earned_gifts(lines: list[dict], today, bill_paise: int = 0) -> list[dict]:
    out = []
    for g in Gift.objects.filter(is_active=True):
        if not running(g.starts_on, g.ends_on, today):
            continue
        n = gift_qty({"scope": g.scope, "scope_ids": g.scope_ids, "buy_qty": g.buy_qty, "stock": g.stock, "trigger": g.trigger, "min_bill_paise": g.min_bill_paise}, lines, bill_paise)
        if n:
            d = gift_dict(g, today)
            out.append({"id": d["id"], "name": g.name, "qty": n, "thumb_url": d["thumb_url"], "trigger": g.trigger, "min_bill_paise": g.min_bill_paise, "worth_paise": g.worth_paise})
    return out


def give_gifts(earned: list[dict], invoice_id) -> list[dict]:
    """The bill is saved: hand over the gifts. Locks each gift row so two bills cannot take the last one; if stock ran short meanwhile, fewer are given.
    Returns what was really given. Call inside the bill's transaction."""
    given = []
    for e in earned:
        g = Gift.objects.select_for_update().filter(pk=e["id"]).first()
        if g is None or not g.is_active:
            continue
        qty = e["qty"] if g.stock is None else min(e["qty"], g.stock)
        if qty < 1:
            continue
        if g.stock is not None:
            g.stock -= qty
            g.save(update_fields=["stock"])
        GiftGiven.objects.create(gift_id=g.id, invoice_id=invoice_id, name=g.name, qty=qty)
        given.append({"id": str(g.id), "name": g.name, "qty": qty, "trigger": g.trigger, "min_bill_paise": g.min_bill_paise, "worth_paise": g.worth_paise})
    return given


def release_gifts(invoice_id) -> None:
    """The bill was cancelled: the gifts go back on the shelf."""
    for row in GiftGiven.objects.filter(invoice_id=invoice_id, released=False):
        g = Gift.objects.select_for_update().filter(pk=row.gift_id).first()
        if g is not None and g.stock is not None:
            g.stock += row.qty
            g.save(update_fields=["stock"])
        row.released = True
        row.save(update_fields=["released"])
