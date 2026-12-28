"""Billing-screen options: what the shop chose, limited by what the plan allows."""
from . import conf
from .models import PosOption
from .service import StoreError

OPTIONS = {"pos_scan": "Scanner on the billing screen", "pos_image_view": "Picture view on the billing screen"}  # key -> title; all default on


def get_options() -> dict:
    stored = dict(PosOption.objects.values_list("key", "value"))
    out = {}
    for key in OPTIONS:
        allowed = conf.feature_allowed(key)
        out[key] = {"allowed": allowed, "enabled": allowed and stored.get(key, "1") == "1"}
    return out


def update_options(actor, data: dict, ip: str = "") -> dict:
    before = get_options()
    new = {}
    for key, value in data.items():
        if key not in OPTIONS:
            raise StoreError("BAD_OPTION", "That option does not exist.")
        if not isinstance(value, bool):
            raise StoreError("BAD_VALUE", "An option is on or off.")
        if value and not before[key]["allowed"]:
            raise StoreError("FEATURE_LOCKED", "This is not included in your plan.", 403)
        new[key] = "1" if value else "0"
    for key, value in new.items():
        PosOption.objects.update_or_create(key=key, defaults={"value": value})
    after = get_options()
    changes = {k: [before[k]["enabled"], after[k]["enabled"]] for k in OPTIONS if before[k]["enabled"] != after[k]["enabled"]}
    if changes:
        conf.audit("store.pos_options_changed", actor=actor, target_type="store", target_id="pos_options", detail=changes, ip=ip)
    return after
