"""Loyalty points: earn on a bill, use them as a discount on a later one. Each step is one transaction; the bill's own transaction calls `settle`."""
from django.db import transaction

from ..core import RuleError, clean_int, clean_note, earned_points, max_redeemable
from . import conf
from .models import Entry, Member, Setting

DEFAULTS = {"enabled": "0", "earn_per_100": "1", "point_value_paise": "100", "min_redeem": "50", "max_redeem_bp": "5000"}


class LoyaltyError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except RuleError as exc:
        raise LoyaltyError(exc.code, exc.message) from None


# ---- settings -------------------------------------------------------------------------------------------------
def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    return {"enabled": m["enabled"] == "1" and conf.feature_allowed(), "earn_per_100": int(m["earn_per_100"]), "point_value_paise": int(m["point_value_paise"]),
            "min_redeem": int(m["min_redeem"]), "max_redeem_bp": int(m["max_redeem_bp"]), "allowed": conf.feature_allowed()}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    if not conf.feature_allowed():
        raise LoyaltyError("FEATURE_LOCKED", "Loyalty points are not included in your plan.", 403)
    before = get_settings()
    put = {}
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise LoyaltyError("BAD_VALUE", "Switch it on or off: true or false.")
        put["enabled"] = "1" if data["enabled"] else "0"
    if "earn_per_100" in data:
        put["earn_per_100"] = str(_wrap(clean_int, data["earn_per_100"], "Points for every 100 rupees", 0, 100))
    if "point_value_paise" in data:
        put["point_value_paise"] = str(_wrap(clean_int, data["point_value_paise"], "Value of one point (paise)", 1, 10_000))
    if "min_redeem" in data:
        put["min_redeem"] = str(_wrap(clean_int, data["min_redeem"], "Smallest number of points to use", 0, 100_000))
    if "max_redeem_bp" in data:
        put["max_redeem_bp"] = str(_wrap(clean_int, data["max_redeem_bp"], "Most of a bill points may pay (basis points)", 100, 10_000))
    for k, v in put.items():
        Setting.objects.update_or_create(key=k, defaults={"value": v})
    after = get_settings()
    if after != before:
        conf.audit("loyalty.settings_changed", actor=actor, target_type="loyalty_settings", target_id="loyalty", detail={k: [before[k], after[k]] for k in after if before[k] != after[k]}, ip=ip)
    return after


# ---- reading --------------------------------------------------------------------------------------------------
def balance(customer_id) -> int:
    m = Member.objects.filter(pk=customer_id).first() if customer_id else None
    return m.balance if m else 0


def entry_dict(e: Entry) -> dict:
    return {"id": e.id, "kind": e.kind, "points": e.points, "ref": e.ref, "note": e.note, "by": e.by, "at": e.at.isoformat()}


def history(customer_id, limit: int = 50) -> list[dict]:
    return [entry_dict(e) for e in Entry.objects.filter(customer_id=customer_id)[:limit]]


# ---- the bill's steps -----------------------------------------------------------------------------------------
def _post(customer_id, kind: str, points: int, *, invoice_id=None, ref: str = "", note: str = "", by: str = "") -> Member:
    m, _ = Member.objects.select_for_update().get_or_create(customer_id=customer_id)
    m.balance += points
    m.save(update_fields=["balance", "updated_at"])
    Entry.objects.create(customer_id=customer_id, kind=kind, points=points, invoice_id=invoice_id, ref=ref, note=note[:200], by=by)
    return m


def quote(customer_id, points: int, pool_paise: int) -> int:
    """The discount (paise) these points give on a bill whose discountable amount is `pool_paise`. Raises when they cannot be used. 0 points = 0."""
    if not points:
        return 0
    s = get_settings()
    if not s["enabled"]:
        raise LoyaltyError("LOYALTY_OFF", "Loyalty points are not switched on.", 409)
    if isinstance(points, bool) or not isinstance(points, int) or points < 0:
        raise LoyaltyError("BAD_POINTS", "Points to use: a whole number.")
    if not customer_id:
        raise LoyaltyError("NO_CUSTOMER", "Choose the customer to use their points.")
    have = balance(customer_id)
    if points > have:
        raise LoyaltyError("NOT_ENOUGH_POINTS", f"The customer has only {have} points.", 409)
    if points < s["min_redeem"]:
        raise LoyaltyError("POINTS_TOO_FEW", f"Use at least {s['min_redeem']} points at a time.", 409)
    top = max_redeemable(have, pool_paise, s["point_value_paise"], s["max_redeem_bp"], s["min_redeem"])
    if points > top:
        raise LoyaltyError("POINTS_TOO_MANY", f"On this bill at most {top} points can be used.", 409)
    return points * s["point_value_paise"]


def settle(actor, customer_id, invoice_id, number: str, *, redeemed: int, discount_paise: int, total_paise: int) -> dict:
    """The bill is saved: take the points used and give the points earned. Call inside the bill's transaction. {} when loyalty is off or there is no customer."""
    s = get_settings()
    if not s["enabled"] or not customer_id:
        return {}
    by = getattr(actor, "email", "") or ""
    if redeemed:
        _post(customer_id, "redeem", -redeemed, invoice_id=invoice_id, ref=number, by=by)
    earned = earned_points(total_paise, s["earn_per_100"])
    m = _post(customer_id, "earn", earned, invoice_id=invoice_id, ref=number, by=by) if earned else Member.objects.filter(pk=customer_id).first()
    return {"earned": earned, "redeemed": redeemed, "discount_paise": discount_paise if redeemed else 0, "balance": m.balance if m else 0}


def reverse(actor, invoice_id, number: str = "") -> None:
    """The bill was cancelled: take back what it earned and give back what it used. Call inside the cancel transaction."""
    by = getattr(actor, "email", "") or ""
    for e in Entry.objects.filter(invoice_id=invoice_id, kind__in=("earn", "redeem")):
        if Entry.objects.filter(invoice_id=invoice_id, kind=e.kind + "_cancel").exists():
            continue
        _post(e.customer_id, e.kind + "_cancel", -e.points, invoice_id=invoice_id, ref=number or e.ref, note="Bill cancelled", by=by)


def adjust(actor, customer_id, data: dict, ip: str = "") -> Entry:
    pts = _wrap(clean_int, data.get("points"), "Points", -100_000, 100_000)
    if pts == 0:
        raise LoyaltyError("BAD_VALUE", "Points: a number other than 0.")
    note = _wrap(clean_note, data.get("note"))
    with transaction.atomic():
        m = _post(customer_id, "adjust", pts, note=note, by=getattr(actor, "email", "") or "")
        if m.balance < 0:
            transaction.set_rollback(True)
            raise LoyaltyError("WOULD_GO_NEGATIVE", "The customer cannot have fewer than 0 points.", 409)
    e = Entry.objects.filter(customer_id=customer_id).first()
    conf.audit("loyalty.adjusted", actor=actor, target_type="customer", target_id=customer_id, detail={"points": pts, "note": note}, ip=ip)
    return e
