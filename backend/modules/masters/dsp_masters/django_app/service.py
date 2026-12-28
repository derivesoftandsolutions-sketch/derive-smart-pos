"""Masters operations: brands, units, tax rates, currencies. One pattern for all four: list, create, update (hide, never delete).
Every change is audited."""
import uuid
from dataclasses import dataclass
from typing import Callable

from django.db import IntegrityError, transaction

from ..core import (RuleError, clean_currency_code, clean_decimals, clean_hsn, clean_name, clean_symbol, clean_unit_code,
                    format_rate, name_key, parse_rate)
from . import conf
from .models import Brand, Currency, Tax, Unit


class MastersError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def valid_id(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


# ---- per-kind field cleaning: returns only the model fields that were sent (all required ones when `existing` is None) ----
def _active(data: dict, out: dict) -> None:
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise MastersError("BAD_ACTIVE", "Active is on or off.")
        out["is_active"] = data["is_active"]


def _need(data: dict, existing, *names: str) -> None:
    if existing is None:
        for n in names:
            if n not in data:
                raise MastersError("MISSING_FIELD", f"'{n}' is needed.")


def _clean_brand(data: dict, existing) -> dict:
    _need(data, existing, "name")
    out: dict = {}
    if "name" in data:
        out["name"] = clean_name(data["name"], "Brand name")
        out["name_key"] = name_key(out["name"])
    _active(data, out)
    return out


def _clean_unit(data: dict, existing) -> dict:
    _need(data, existing, "code", "name")
    out: dict = {}
    if "code" in data:
        code = clean_unit_code(data["code"])
        if existing is not None and code != existing.code:
            raise MastersError("CODE_LOCKED", "A unit's code cannot be changed. Hide it and make a new unit instead.")
        out["code"] = code
    if "name" in data:
        out["name"] = clean_name(data["name"], "Unit name")
    if "decimals" in data:
        out["decimals"] = clean_decimals(data["decimals"], 3)
    _active(data, out)
    return out


def _clean_tax(data: dict, existing) -> dict:
    _need(data, existing, "name", "rate")
    out: dict = {}
    if "name" in data:
        out["name"] = clean_name(data["name"], "Tax name")
        out["name_key"] = name_key(out["name"])
    if "rate" in data:
        out["rate_bp"] = parse_rate(data["rate"])
    if "hsn" in data:
        out["hsn"] = clean_hsn(data["hsn"])
    _active(data, out)
    return out


def _clean_currency(data: dict, existing) -> dict:
    _need(data, existing, "code", "symbol", "name")
    out: dict = {}
    if "code" in data:
        out["code"] = clean_currency_code(data["code"])
    if "symbol" in data:
        out["symbol"] = clean_symbol(data["symbol"])
    if "name" in data:
        out["name"] = clean_name(data["name"], "Currency name")
    if "decimals" in data:
        out["decimals"] = clean_decimals(data["decimals"], 3)
    if "is_default" in data:
        if not isinstance(data["is_default"], bool):
            raise MastersError("BAD_DEFAULT", "Default is on or off.")
        out["is_default"] = data["is_default"]
    _active(data, out)
    return out


# ---- per-kind answers ---------------------------------------------------------------------------------------------------
def _brand_dict(b: Brand) -> dict:
    return {"id": str(b.id), "name": b.name, "is_active": b.is_active}


def _unit_dict(u: Unit) -> dict:
    return {"id": str(u.id), "code": u.code, "name": u.name, "decimals": u.decimals, "is_active": u.is_active}


def _tax_dict(t: Tax) -> dict:
    return {"id": str(t.id), "name": t.name, "rate_bp": t.rate_bp, "rate": format_rate(t.rate_bp), "hsn": t.hsn, "is_active": t.is_active}


def _currency_dict(c: Currency) -> dict:
    return {"id": str(c.id), "code": c.code, "symbol": c.symbol, "name": c.name, "decimals": c.decimals,
            "is_default": c.is_default, "is_active": c.is_active}


@dataclass(frozen=True)
class Kind:
    model: type
    singular: str
    unique_field: str  # the field whose clash means "already exists"
    clash_code: str
    clean: Callable
    to_dict: Callable
    order: tuple


KINDS = {
    "brands": Kind(Brand, "brand", "name_key", "NAME_TAKEN", _clean_brand, _brand_dict, ("name_key",)),
    "units": Kind(Unit, "unit", "code", "CODE_TAKEN", _clean_unit, _unit_dict, ("code",)),
    "taxes": Kind(Tax, "tax", "name_key", "NAME_TAKEN", _clean_tax, _tax_dict, ("rate_bp", "name_key")),
    "currencies": Kind(Currency, "currency", "code", "CODE_TAKEN", _clean_currency, _currency_dict, ("-is_default", "code")),
}


def _clash(kind: Kind) -> MastersError:
    word = "name" if kind.unique_field == "name_key" else "code"
    return MastersError(kind.clash_code, f"A {kind.singular} with that {word} already exists (hidden ones count).", 409)


def list_rows(kind: Kind, active: str = "1") -> list:
    rows = kind.model.objects.all()
    if active in ("1", "0"):
        rows = rows.filter(is_active=active == "1")
    return list(rows.order_by(*kind.order))


# ---- currency default rule ----------------------------------------------------------------------------------------------
def _apply_default_rule(fields: dict, existing: Currency | None) -> dict:
    """Exactly one active currency is the default. Making one the default un-defaults the rest; the default cannot be hidden or
    un-defaulted directly (choose another default instead). The very first currency becomes the default on its own."""
    fields = dict(fields)
    if existing is not None and existing.is_default:
        if fields.get("is_default") is False or fields.get("is_active") is False:
            raise MastersError("DEFAULT_NEEDED", "This is the default currency. Make another one the default first.")
    if fields.get("is_default") is True:
        fields["is_active"] = True
    if existing is None and "is_default" not in fields and not Currency.objects.filter(is_default=True).exists():
        fields["is_default"] = True
        fields["is_active"] = True
    return fields


def _write(kind: Kind, obj, fields: dict):
    try:
        with transaction.atomic():
            clash = kind.model.objects.filter(**{kind.unique_field: fields[kind.unique_field]}) if kind.unique_field in fields else None
            if clash is not None and obj is not None:
                clash = clash.exclude(pk=obj.pk)
            if clash is not None and clash.exists():
                raise _clash(kind)
            if kind.model is Currency and fields.get("is_default"):
                Currency.objects.filter(is_default=True).update(is_default=False)
            if obj is None:
                return kind.model.objects.create(**fields)
            for k, v in fields.items():
                setattr(obj, k, v)
            obj.save(update_fields=list(fields) or None)
            return obj
    except IntegrityError:
        raise _clash(kind) from None


def create(kind_name: str, actor, data: dict, ip: str = ""):
    kind = KINDS[kind_name]
    try:
        fields = kind.clean(data, None)
    except RuleError as exc:
        raise MastersError(exc.code, str(exc)) from None
    if kind.model is Currency:
        fields = _apply_default_rule(fields, None)
    obj = _write(kind, None, fields)
    conf.audit(f"masters.{kind.singular}_created", actor=actor, target_type=kind.singular, target_id=obj.id, detail=kind.to_dict(obj), ip=ip)
    return obj


def update(kind_name: str, actor, obj, data: dict, ip: str = ""):
    kind = KINDS[kind_name]
    before = kind.to_dict(obj)
    try:
        fields = kind.clean(data, obj)
    except RuleError as exc:
        raise MastersError(exc.code, str(exc)) from None
    if kind.model is Currency:
        fields = _apply_default_rule(fields, obj)
    obj = _write(kind, obj, fields)
    after = kind.to_dict(obj)
    changed = {k: [before[k], after[k]] for k in after if before[k] != after[k]}
    if changed:
        conf.audit(f"masters.{kind.singular}_changed", actor=actor, target_type=kind.singular, target_id=obj.id, detail=changed, ip=ip)
    return obj
