"""Shop details. One profile; every change is audited with what changed."""
from ..core import (GST_STATES, RuleError, clean_code_prefix, clean_email, clean_gstin, clean_phone, clean_pincode, clean_state, clean_text, clean_upi)
from . import conf
from .models import StoreProfile

BUSINESS_TYPES = ("reseller", "manufacturer")
FIELDS = ("name", "code_prefix", "address", "city", "state_code", "pincode", "phone", "email", "gstin", "upi_id", "business_type", "footer", "terms")


class StoreError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def profile_dict(row: StoreProfile | None = None) -> dict:
    row = row or StoreProfile.objects.filter(pk=1).first() or StoreProfile()
    out = {f: getattr(row, f) for f in FIELDS}
    out["state_name"] = GST_STATES.get(row.state_code, "")
    out["complete"] = bool(row.name and row.address and row.state_code)  # enough to print a proper bill header
    return out


def _clean(data: dict) -> dict:
    out = {}
    if "name" in data:
        out["name"] = clean_text(data["name"], "The shop name", 80)
    if "code_prefix" in data:
        out["code_prefix"] = clean_code_prefix(data["code_prefix"])
    if "address" in data:
        out["address"] = clean_text(data["address"], "The address", 300, multiline=True)
    if "city" in data:
        out["city"] = clean_text(data["city"], "The city", 60)
    if "state_code" in data:
        out["state_code"] = clean_state(data["state_code"])
    if "pincode" in data:
        out["pincode"] = clean_pincode(data["pincode"])
    if "phone" in data:
        out["phone"] = clean_phone(data["phone"])
    if "email" in data:
        out["email"] = clean_email(data["email"])
    if "gstin" in data:
        out["gstin"] = clean_gstin(data["gstin"])
    if "upi_id" in data:
        out["upi_id"] = clean_upi(data["upi_id"])
    if "business_type" in data:
        if data["business_type"] not in BUSINESS_TYPES:
            raise RuleError("BAD_BUSINESS_TYPE", "Choose reseller or manufacturer.")
        out["business_type"] = data["business_type"]
    if "footer" in data:
        out["footer"] = clean_text(data["footer"], "The bill footer", 200)
    if "terms" in data:
        out["terms"] = clean_text(data["terms"], "The terms", 2000, multiline=True)
    return out


def update_profile(actor, data: dict, ip: str = "") -> dict:
    try:
        new = _clean(data)
    except RuleError as exc:
        raise StoreError(exc.code, str(exc)) from None
    row = StoreProfile.objects.filter(pk=1).first() or StoreProfile(pk=1)
    before = {f: getattr(row, f) for f in FIELDS}
    merged = {**before, **new}
    if merged["gstin"]:
        if not merged["state_code"] or "gstin" in new and "state_code" not in new:
            merged["state_code"] = merged["gstin"][:2]  # the GSTIN starts with the state code
        elif merged["state_code"] != merged["gstin"][:2]:
            raise StoreError("GSTIN_STATE", "The GSTIN belongs to a different state than the one chosen.")
    for key, value in merged.items():
        setattr(row, key, value)
    row.save()
    changes = {k: [before[k], merged[k]] for k in FIELDS if before[k] != merged[k]}
    if changes:
        conf.audit("store.updated", actor=actor, target_type="store", target_id="1", detail={"changes": {k: v for k, v in changes.items() if k != "terms"}, "terms_changed": "terms" in changes}, ip=ip)
    return profile_dict(row)
