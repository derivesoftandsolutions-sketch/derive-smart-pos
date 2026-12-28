"""Catalog operations. Every change is audited; stock changes only through `adjust_stock` (one movement row each)."""
import uuid

from django.db import IntegrityError, transaction
from django.db.models import F, Q

from dsp_masters.core import format_rate

from ..core import (REASONS, SYSTEM_REASONS, RuleError, clean_code, clean_hsn, clean_name, clean_prefix, format_qty, is_low, make_code, name_key,
                    parse_optional_rupees, parse_qty, parse_rupees)
from . import conf
from dsp_masters.django_app.models import Brand, Tax

from .images import image_dicts
from .models import Category, Product, Setting, StockMovement

DEFAULTS = {"low_stock_default": "20", "allow_negative_stock": "0", "barcode_prefix": "P",
            "item_code_auto": "1", "item_code_prefix": "ITM", "item_code_digits": "4"}


class CatalogError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _rule(exc: RuleError) -> CatalogError:
    return CatalogError(exc.code, str(exc), 400)


# ---- settings -------------------------------------------------------------------------------------------------
def get_settings() -> dict:
    stored = dict(Setting.objects.values_list("key", "value"))
    merged = {**DEFAULTS, **stored}
    shared = conf.shared_prefix()
    return {"low_stock_default": int(merged["low_stock_default"]), "allow_negative_stock": merged["allow_negative_stock"] == "1",
            "barcode_prefix": merged["barcode_prefix"], "item_code_auto": merged["item_code_auto"] == "1",
            "item_code_prefix": shared or merged["item_code_prefix"], "item_code_prefix_shared": bool(shared), "item_code_digits": int(merged["item_code_digits"]),
            "next_item_code": preview_item_code(merged)}


def preview_item_code(merged: dict | None = None) -> str:
    """The code the next new product will get (not reserved; a taken code is skipped when the product is saved)."""
    if merged is None:
        merged = {**DEFAULTS, **dict(Setting.objects.values_list("key", "value"))}
    number = int(merged.get("item_code_next", "1"))
    for _ in range(100_000):
        code = make_code(conf.shared_prefix() or merged["item_code_prefix"], number, int(merged["item_code_digits"]))
        if not Product.objects.filter(Q(barcode=code) | Q(code=code)).exists():
            return code
        number += 1
    return ""


def next_item_code() -> str:
    """Take the next unused item code, like RS0001. Call inside a transaction."""
    stored = dict(Setting.objects.filter(key__in=["item_code_prefix", "item_code_digits", "item_code_next"]).values_list("key", "value"))
    merged = {**DEFAULTS, **stored}
    number = int(merged.get("item_code_next", "1"))
    for _ in range(100_000):
        code = make_code(conf.shared_prefix() or merged["item_code_prefix"], number, int(merged["item_code_digits"]))
        number += 1
        if not Product.objects.filter(Q(barcode=code) | Q(code=code)).exists():
            Setting.objects.update_or_create(key="item_code_next", defaults={"value": str(number)})
            return code
    raise CatalogError("NO_CODE", "Could not find a free item code. Check the item code settings.", 409)


def update_settings(actor, data: dict, ip: str = "") -> dict:
    before = get_settings()
    new = {}
    if "low_stock_default" in data:
        v = data["low_stock_default"]
        if isinstance(v, bool) or not isinstance(v, (int, str)) or not str(v).strip().isdigit() or int(v) > 1_000_000:
            raise CatalogError("BAD_SETTING", "The low-stock level is a whole number, 0 or more.")
        new["low_stock_default"] = str(int(v))
    if "allow_negative_stock" in data:
        if not isinstance(data["allow_negative_stock"], bool):
            raise CatalogError("BAD_SETTING", "Selling below zero stock is on or off.")
        new["allow_negative_stock"] = "1" if data["allow_negative_stock"] else "0"
    if "barcode_prefix" in data:
        try:
            new["barcode_prefix"] = clean_prefix(data["barcode_prefix"])
        except RuleError as exc:
            raise _rule(exc) from None
    if "item_code_auto" in data:
        if not isinstance(data["item_code_auto"], bool):
            raise CatalogError("BAD_SETTING", "Automatic item codes are on or off.")
        new["item_code_auto"] = "1" if data["item_code_auto"] else "0"
    if "item_code_prefix" in data:
        try:
            wanted = clean_prefix(data["item_code_prefix"])
        except RuleError as exc:
            raise _rule(exc) from None
        if conf.shared_prefix() and wanted != conf.shared_prefix():
            raise CatalogError("BAD_SETTING", f"The shop code {conf.shared_prefix()} starts every item code. Change it in Store Settings, Shop details.")
        if not conf.shared_prefix():
            new["item_code_prefix"] = wanted
    if "item_code_digits" in data:
        v = data["item_code_digits"]
        if isinstance(v, bool) or not isinstance(v, (int, str)) or not str(v).strip().isdigit() or not 1 <= int(v) <= 8:
            raise CatalogError("BAD_SETTING", "The number of digits is from 1 to 8.")
        new["item_code_digits"] = str(int(v))
    with transaction.atomic():
        for key, value in new.items():
            Setting.objects.update_or_create(key=key, defaults={"value": value})
    after = get_settings()
    if after != before:
        conf.audit("catalog.settings_changed", actor=actor, target_type="catalog_settings", target_id="catalog",
                   detail={k: [before[k], after[k]] for k in after if k not in ("next_item_code", "item_code_prefix_shared") and before[k] != after[k]}, ip=ip)
    return after


# ---- categories -------------------------------------------------------------------------------------------------
def category_dict(c: Category) -> dict:
    return {"id": str(c.id), "name": c.name, "is_active": c.is_active, "product_count": c.products.filter(is_active=True).count()}


def list_categories() -> list[Category]:
    return list(Category.objects.order_by("name_key"))


def create_category(actor, name, ip: str = "") -> Category:
    try:
        name = clean_name(name, "Category name")
    except RuleError as exc:
        raise _rule(exc) from None
    try:
        with transaction.atomic():
            cat = Category.objects.create(name=name, name_key=name_key(name))
    except IntegrityError:
        raise CatalogError("NAME_TAKEN", "There is already a category with that name.", 409) from None
    conf.audit("category.created", actor=actor, target_type="category", target_id=cat.id, detail={"name": name}, ip=ip)
    return cat


def update_category(actor, cat: Category, data: dict, ip: str = "") -> Category:
    changes = {}
    if "name" in data:
        try:
            name = clean_name(data["name"], "Category name")
        except RuleError as exc:
            raise _rule(exc) from None
        if name != cat.name:
            changes["name"] = [cat.name, name]
            cat.name, cat.name_key = name, name_key(name)
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise CatalogError("BAD_VALUE", "Active is on or off.")
        if data["is_active"] != cat.is_active:
            changes["is_active"] = [cat.is_active, data["is_active"]]
            cat.is_active = data["is_active"]
    if not changes:
        return cat
    try:
        with transaction.atomic():
            cat.save()
    except IntegrityError:
        raise CatalogError("NAME_TAKEN", "There is already a category with that name.", 409) from None
    conf.audit("category.updated", actor=actor, target_type="category", target_id=cat.id, detail=changes, ip=ip)
    return cat


def valid_id(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


def _category(value) -> Category | None:
    if value in (None, ""):
        return None
    cat = Category.objects.filter(pk=str(value)).first() if valid_id(value) else None
    if cat is None:
        raise CatalogError("BAD_CATEGORY", "That category does not exist.")
    return cat


def _master(model, value, current_id, code: str, what: str):
    """A brand or tax rate chosen from the masters. Empty clears it. A hidden one is refused, unless the product already has it."""
    if value in (None, ""):
        return None
    row = model.objects.filter(pk=str(value)).first() if valid_id(value) else None
    if row is None:
        raise CatalogError(code, f"That {what} does not exist.")
    if not row.is_active and str(row.pk) != str(current_id or ""):
        raise CatalogError(code, f"That {what} is hidden. Choose another.")
    return row


# ---- products ---------------------------------------------------------------------------------------------------
def product_dict(p: Product, default_level_milli: int | None = None, units_map: dict | None = None, with_cost: bool = True) -> dict:
    if default_level_milli is None:
        default_level_milli = get_settings()["low_stock_default"] * 1000
    return {
        "id": str(p.id), "code": p.code or "", "barcode": p.barcode or "", "name": p.name,
        "category_id": str(p.category_id) if p.category_id else "", "category_name": p.category.name if p.category_id else "",
        "brand_id": str(p.brand_id) if p.brand_id else "", "brand_name": p.brand.name if p.brand_id else "",
        "unit": p.unit, "unit_decimals": (units_map if units_map is not None else conf.units(include_hidden=True)).get(p.unit, 0),
        "price_paise": p.price_paise, "tax_inclusive": p.tax_inclusive,
        "tax_id": str(p.tax_id) if p.tax_id else "", "tax_name": p.tax.name if p.tax_id else "",
        "gst_rate_bp": p.tax.rate_bp if p.tax_id else 0, "gst_rate": format_rate(p.tax.rate_bp) if p.tax_id else "0", "hsn": p.hsn,
        "track_stock": p.track_stock, "stock": format_qty(p.stock_milli), "stock_milli": p.stock_milli,
        "reorder": "" if p.reorder_milli is None else format_qty(p.reorder_milli),
        "low_stock": is_low(p.track_stock, p.stock_milli, p.reorder_milli, default_level_milli),
        "out_of_stock": p.track_stock and p.stock_milli <= 0,
        "is_active": p.is_active,
        "images": (imgs := image_dicts(p)), "image_url": imgs[0]["thumb_url"] if imgs else "",
        "mrp_paise": p.mrp_paise, "discount_bp": (p.mrp_paise - p.price_paise) * 10000 // p.mrp_paise if p.mrp_paise and p.mrp_paise > p.price_paise else 0,
        # what the shop paid and what it earns per unit: only for people who may edit products (a cashier never sees them)
        "cost_paise": p.cost_paise if with_cost else None,
        "margin_paise": p.price_paise - p.cost_paise if with_cost and p.cost_paise is not None else None,
    }


def list_products(*, q: str = "", category: str = "", brand: str = "", active: str = "1", low: bool = False, barcode: str = "",
                  limit: int = 50, offset: int = 0) -> tuple[list[Product], int]:
    qs = Product.objects.select_related("category", "brand", "tax").prefetch_related("images").order_by("name", "id")
    if active in ("1", "0"):
        qs = qs.filter(is_active=(active == "1"))
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(code__icontains=q) | Q(barcode__icontains=q))
    if barcode:  # what a scanner typed: our own scan code, a pack's barcode, or the shop's item code
        qs = qs.filter(Q(barcode=barcode) | Q(code=barcode))
    if category == "none":
        qs = qs.filter(category__isnull=True)
    elif category:
        qs = qs.filter(category_id=category) if valid_id(category) else qs.none()
    if brand == "none":
        qs = qs.filter(brand__isnull=True)
    elif brand:
        qs = qs.filter(brand_id=brand) if valid_id(brand) else qs.none()
    if low:
        level = get_settings()["low_stock_default"] * 1000
        qs = qs.filter(track_stock=True).filter(Q(reorder_milli__isnull=False, stock_milli__lte=F("reorder_milli")) |
                                               Q(reorder_milli__isnull=True, stock_milli__lte=level))
    total = qs.count()
    return list(qs[offset:offset + limit]), total


def _fields(data: dict, current: Product | None) -> dict:
    """Validated model fields from the request. Only keys present are returned (so PATCH changes only those)."""
    out = {}
    try:
        if "name" in data or current is None:
            out["name"] = clean_name(data.get("name"), "Product name")
        if "code" in data:
            out["code"] = clean_code(data["code"], "The item code")
        if "barcode" in data:
            out["barcode"] = clean_code(data["barcode"], "The barcode")
        if "category_id" in data:
            out["category"] = _category(data["category_id"])
        if "brand_id" in data:
            out["brand"] = _master(Brand, data["brand_id"], current.brand_id if current else None, "BAD_BRAND", "brand")
        if "tax_id" in data:
            out["tax"] = _master(Tax, data["tax_id"], current.tax_id if current else None, "BAD_TAX", "tax rate")
        if "unit" in data or current is None:
            unit = data.get("unit", "pcs")
            if unit not in conf.units() and not (current is not None and unit == current.unit):
                raise RuleError("BAD_UNIT", "Choose a unit from the list.")
            out["unit"] = unit
        if "price" in data or current is None:
            out["price_paise"] = parse_rupees(data.get("price"))
        if "cost" in data:
            out["cost_paise"] = parse_optional_rupees(data["cost"])
        if "mrp" in data:
            out["mrp_paise"] = parse_optional_rupees(data["mrp"])
        if "tax_inclusive" in data:
            if not isinstance(data["tax_inclusive"], bool):
                raise RuleError("BAD_VALUE", "Price includes GST is on or off.")
            out["tax_inclusive"] = data["tax_inclusive"]
        if "hsn" in data:
            out["hsn"] = clean_hsn(data["hsn"])
        if "track_stock" in data:
            if not isinstance(data["track_stock"], bool):
                raise RuleError("BAD_VALUE", "Track stock is on or off.")
            out["track_stock"] = data["track_stock"]
        if "is_active" in data:
            if not isinstance(data["is_active"], bool):
                raise RuleError("BAD_VALUE", "Active is on or off.")
            out["is_active"] = data["is_active"]
        unit = out.get("unit", current.unit if current else "pcs")
        if "reorder" in data:
            out["reorder_milli"] = None if data["reorder"] in (None, "") else parse_qty(data["reorder"], unit, conf.units(include_hidden=True))
        price = out.get("price_paise", current.price_paise if current else None)
        mrp = out["mrp_paise"] if "mrp_paise" in out else (current.mrp_paise if current else None)
        if mrp is not None and price is not None and price > mrp:
            raise RuleError("PRICE_ABOVE_MRP", "The selling price cannot be above the MRP.")
    except RuleError as exc:
        raise _rule(exc) from None
    return out


def _snapshot(p: Product, keys) -> dict:
    names = {"category": p.category if p.category_id else None, "brand": p.brand if p.brand_id else None, "tax": p.tax if p.tax_id else None}
    return {k: ((names[k].name if names[k] else None) if k in names else getattr(p, k, None)) for k in keys}


def next_barcode() -> str:
    """The next unused scan code, like P00000001. Call inside a transaction. Codes already used by a barcode or an item code are skipped,
    so a shop that typed its own P00000003 never gets a clash."""
    prefix = get_settings()["barcode_prefix"]
    row, _ = Setting.objects.get_or_create(key="barcode_next", defaults={"value": "1"})
    number = int(row.value)
    for _ in range(100_000):
        code = make_code(prefix, number)
        number += 1
        if not Product.objects.filter(Q(barcode=code) | Q(code=code)).exists():
            Setting.objects.filter(key="barcode_next").update(value=str(number))
            return code
    raise CatalogError("NO_CODE", "Could not find a free scan code. Check the code prefix setting.", 409)


def generate_barcode(actor, p: Product, ip: str = "") -> Product:
    """Give a product a scan code of the shop's own (printed as a QR or barcode label). A product that has one keeps it."""
    with transaction.atomic():
        p = Product.objects.get(pk=p.pk)
        if p.barcode:
            raise CatalogError("CODE_EXISTS", "This product already has a scan code.", 409)
        p.barcode = next_barcode()
        p.save(update_fields=["barcode", "updated_at"])
    conf.audit("product.barcode_generated", actor=actor, target_type="product", target_id=p.id, detail={"name": p.name, "barcode": p.barcode}, ip=ip)
    return p


def _taken(exc: IntegrityError) -> CatalogError:
    text = str(exc)
    what = "barcode" if "barcode" in text else "item code"
    return CatalogError("CODE_TAKEN", f"Another product already has that {what}.", 409)


def create_product(actor, data: dict, ip: str = "") -> Product:
    fields = _fields(data, None)
    opening = 0
    if data.get("stock") not in (None, ""):
        try:
            opening = parse_qty(data["stock"], fields["unit"], conf.units(include_hidden=True))
        except RuleError as exc:
            raise _rule(exc) from None
    try:
        with transaction.atomic():
            if not fields.get("code") and get_settings()["item_code_auto"]:
                fields["code"] = next_item_code()
            if data.get("auto_barcode") is True and not fields.get("barcode"):
                fields["barcode"] = next_barcode()
            p = Product.objects.create(**fields, stock_milli=opening)
            if opening:
                StockMovement.objects.create(product=p, delta_milli=opening, balance_milli=opening, reason="opening",
                                             actor_name=getattr(actor, "email", ""))
    except IntegrityError as exc:
        raise _taken(exc) from None
    conf.audit("product.created", actor=actor, target_type="product", target_id=p.id,
               detail={"name": p.name, "price_paise": p.price_paise, "cost_paise": p.cost_paise, "mrp_paise": p.mrp_paise, "tax": p.tax.name if p.tax_id else "", "code": p.code or "", "barcode": p.barcode or "", "opening_stock": format_qty(opening)}, ip=ip)
    return p


def update_product(actor, p: Product, data: dict, ip: str = "") -> Product:
    fields = _fields(data, p)
    if "unit" in fields and fields["unit"] != p.unit and p.stock_milli != 0:
        raise CatalogError("UNIT_LOCKED", "Bring the stock to zero before changing the unit.", 400)
    before = _snapshot(p, fields.keys())
    for key, value in fields.items():
        setattr(p, key, value)
    after = _snapshot(p, fields.keys())
    changes = {k: [before[k], after[k]] for k in fields if before[k] != after[k]}
    if not changes:
        return p
    try:
        with transaction.atomic():
            p.save()
    except IntegrityError as exc:
        raise _taken(exc) from None
    action = "product.price_changed" if {"price_paise", "cost_paise", "mrp_paise"} & changes.keys() else "product.updated"
    conf.audit(action, actor=actor, target_type="product", target_id=p.id, detail={"name": p.name, "changes": changes}, ip=ip)
    return p


def adjust_stock(actor, p: Product, qty, reason: str, note: str = "", ip: str = "", *, system: bool = False) -> StockMovement:
    """Add (positive) or remove (negative) stock. One movement row records who, why and the balance after."""
    if not (system and reason in SYSTEM_REASONS) and (reason not in REASONS or reason == "opening"):
        raise CatalogError("BAD_REASON", "Choose a reason: " + ", ".join(r for r in REASONS if r != "opening") + ".")
    if not isinstance(note, str) or len(note) > 200:
        raise CatalogError("BAD_NOTE", "The note is at most 200 characters.")
    try:
        delta = parse_qty(qty, p.unit, conf.units(include_hidden=True), signed=True)
    except RuleError as exc:
        raise _rule(exc) from None
    if delta == 0:
        raise CatalogError("BAD_QTY", "The change cannot be zero.")
    with transaction.atomic():
        p = Product.objects.get(pk=p.pk)  # fresh row inside the write transaction (SQLite takes the write lock here)
        if not p.track_stock:
            raise CatalogError("NOT_TRACKED", "Stock is not tracked for this product.")
        new = p.stock_milli + delta
        if new < 0 and not get_settings()["allow_negative_stock"]:
            raise CatalogError("WOULD_GO_NEGATIVE", f"Only {format_qty(p.stock_milli)} {p.unit} in stock.", 409)
        Product.objects.filter(pk=p.pk).update(stock_milli=new)
        move = StockMovement.objects.create(product=p, delta_milli=delta, balance_milli=new, reason=reason,
                                            note=note.strip(), actor_name=getattr(actor, "email", ""))
    conf.audit("stock.adjusted", actor=actor, target_type="product", target_id=p.id,
               detail={"name": p.name, "change": format_qty(delta), "balance": format_qty(new), "reason": reason}, ip=ip)
    return move


def movement_dict(m: StockMovement) -> dict:
    return {"id": m.id, "change": format_qty(m.delta_milli), "balance": format_qty(m.balance_milli), "reason": m.reason,
            "note": m.note, "by": m.actor_name, "at": m.at.isoformat()}
