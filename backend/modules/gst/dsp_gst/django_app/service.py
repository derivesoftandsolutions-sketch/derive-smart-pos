import datetime as dt

from django.db import transaction

from ..core import DEFAULT_B2CL_LIMIT_PAISE, build, checks, itc, pos_label, three_b
from . import conf
from .models import Setting


class GstError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


DEFAULTS = {"enabled": "0", "b2cl_limit_paise": str(DEFAULT_B2CL_LIMIT_PAISE), "filing": "monthly"}


def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    allowed = conf.feature_allowed()
    return {"allowed": allowed, "enabled": m["enabled"] == "1" and allowed, "b2cl_limit_paise": int(m["b2cl_limit_paise"]), "filing": m["filing"]}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    if not conf.feature_allowed():
        raise GstError("FEATURE_LOCKED", "GST reports are not included in your plan.", 403)
    before = get_settings()
    put: dict[str, str] = {}
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise GstError("BAD_VALUE", "On or off.")
        put["enabled"] = "1" if data["enabled"] else "0"
    if "filing" in data:
        if data["filing"] not in ("monthly", "quarterly"):
            raise GstError("BAD_VALUE", "Filing is monthly or quarterly.")
        put["filing"] = data["filing"]
    if "b2cl_limit_paise" in data:
        v = data["b2cl_limit_paise"]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 100_000_000_00:
            raise GstError("BAD_VALUE", "The limit is an amount in rupees.")
        put["b2cl_limit_paise"] = str(v)
    with transaction.atomic():
        for k, v in put.items():
            Setting.objects.update_or_create(key=k, defaults={"value": v})
    after = get_settings()
    if put:
        conf.audit("gst.settings_changed", actor=actor, target_type="gst", detail={"before": before, "after": after}, ip=ip)
    return after


def _period(frm, to) -> tuple[dt.date, dt.date]:
    try:
        a, b = dt.date.fromisoformat(str(frm)), dt.date.fromisoformat(str(to))
    except ValueError:
        raise GstError("BAD_DATE", "Choose the dates (year-month-day).") from None
    if b < a:
        raise GstError("BAD_DATE", "The end date is before the start date.")
    if (b - a).days > 400:
        raise GstError("BAD_DATE", "Choose at most about a year at a time.")
    return a, b


def report(frm, to) -> dict:
    s = get_settings()
    if not s["allowed"]:
        raise GstError("FEATURE_LOCKED", "GST reports are not included in your plan.", 403)
    src = conf.source()
    if src is None:
        raise GstError("NO_SOURCE", "GST is not connected to the billing data.", 500)
    a, b = _period(frm, to)
    shop = src.shop()
    invoices, notes = src.invoices(a, b), src.notes(a, b)
    state = shop.get("state_code") or ""
    rep = build(invoices, notes, state, s["b2cl_limit_paise"])
    rep["itc"] = itc(src.purchases(a, b) if hasattr(src, "purchases") else [], state)
    rep["gstr3b"] = three_b(rep, state)
    rep["checks"] = checks(invoices, shop)
    rep["period"] = {"from": a.isoformat(), "to": b.isoformat()}
    rep["shop"] = {"name": shop.get("name", ""), "gstin": shop.get("gstin", ""), "state_code": state, "state": pos_label(state) if state else ""}
    rep["enabled"] = s["enabled"]
    return rep
