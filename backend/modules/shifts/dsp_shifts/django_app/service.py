"""Shifts: open with a float, move cash in and out, close with a count. One transaction per step."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..core import clean_note, clean_paise, difference, expected_cash, verdict
from . import conf, figures
from .models import CashMove, Setting, Shift

DEFAULTS = {"note_over_paise": "0", "require_shift": "0"}      # a difference of up to this much (paise) needs no explanation; 0 = every difference needs one
MAX_TOLERANCE = 100_00                   # never more than 100 rupees


class ShiftsError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except ValueError as exc:
        raise ShiftsError("BAD_VALUE", str(exc)) from None


# ---- settings -------------------------------------------------------------------------------------------------
def get_settings() -> dict:
    merged = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    return {"note_over_paise": int(merged["note_over_paise"]), "require_shift": merged["require_shift"] == "1"}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    before = get_settings()
    if "note_over_paise" in data:
        v = _wrap(clean_paise, data["note_over_paise"], "The allowed difference")
        if v > MAX_TOLERANCE:
            raise ShiftsError("BAD_SETTING", "The allowed difference can be at most 100 rupees.")
        Setting.objects.update_or_create(key="note_over_paise", defaults={"value": str(v)})
    if "require_shift" in data:
        if not isinstance(data["require_shift"], bool):
            raise ShiftsError("BAD_SETTING", "Switch it on or off: true or false.")
        Setting.objects.update_or_create(key="require_shift", defaults={"value": "1" if data["require_shift"] else "0"})
    after = get_settings()
    if after != before:
        conf.audit("shifts.settings_changed", actor=actor, target_type="shifts_settings", target_id="shifts", detail={k: [before[k], after[k]] for k in after if before[k] != after[k]}, ip=ip)
    return after


# ---- reading --------------------------------------------------------------------------------------------------
def open_shift(user) -> Shift | None:
    return Shift.objects.filter(user_id=str(user.id), status="open").first()


def _live(shift: Shift) -> dict:
    """The figures of a shift as they stand now (open) or as they were frozen (closed)."""
    if shift.status == "closed" and shift.figures:
        return shift.figures
    return _compute(shift, shift.closed_at)


def _compute(shift: Shift, end) -> dict:
    from django.db.models import Sum
    email = shift.user_name
    f = figures.collect(shift.user_id, email, shift.opened_at, end)
    moves = {k: v or 0 for k, v in (shift.moves.values("kind").annotate(s=Sum("amount_paise")).values_list("kind", "s"))}
    f["moves_in_paise"], f["moves_out_paise"] = moves.get("in", 0), moves.get("out", 0)
    f["expected_paise"] = expected_cash(opening=shift.opening_paise, cash_sales=f["sales"]["cash"], cash_payments=f["payments"]["cash"] + f["gift_sold"]["cash"], moves_in=f["moves_in_paise"],
                                        cash_cancelled=f["cancelled"]["cash"], cash_refunded=f["refunds"]["cash"] + f["gift_refunded"]["cash"], moves_out=f["moves_out_paise"])
    return f


def move_dict(m: CashMove) -> dict:
    return {"id": m.id, "kind": m.kind, "amount_paise": m.amount_paise, "reason": m.reason, "at": m.at.isoformat()}


def shift_dict(s: Shift, *, detail: bool = True) -> dict:
    out = {"id": str(s.id), "user_id": s.user_id, "user_name": s.user_name, "status": s.status, "opening_paise": s.opening_paise, "opened_at": s.opened_at.isoformat(),
           "closed_at": s.closed_at.isoformat() if s.closed_at else None, "expected_paise": s.expected_paise, "counted_paise": s.counted_paise,
           "difference_paise": s.difference_paise, "verdict": verdict(s.difference_paise) if s.difference_paise is not None else None, "close_note": s.close_note}
    if detail:
        f = _live(s)
        out["figures"] = f
        if s.status == "open":
            out["expected_paise"] = f["expected_paise"]
        out["moves"] = [move_dict(m) for m in s.moves.all()]
    return out


def get_shift(pk) -> Shift | None:
    try:
        return Shift.objects.prefetch_related("moves").filter(pk=pk).first()
    except (ValueError, TypeError):
        return None


def list_shifts(*, user_id: str = "", limit: int = 50, offset: int = 0, status: str = ""):
    rows = Shift.objects.all()
    if user_id:
        rows = rows.filter(user_id=user_id)
    if status in ("open", "closed"):
        rows = rows.filter(status=status)
    return list(rows[offset:offset + limit]), rows.count()


# ---- doing ----------------------------------------------------------------------------------------------------
def start(user, data: dict, ip: str = "") -> Shift:
    opening = _wrap(clean_paise, data.get("opening_paise", 0), "The float")
    try:
        with transaction.atomic():
            s = Shift.objects.create(user_id=str(user.id), user_name=getattr(user, "email", "") or "", opening_paise=opening)
    except IntegrityError:
        raise ShiftsError("ALREADY_OPEN", "You already have a shift open. Close it first.", 409) from None
    conf.audit("shift.opened", actor=user, target_type="shift", target_id=s.id, detail={"opening_paise": opening}, ip=ip)
    return s


def add_move(user, data: dict, ip: str = "") -> CashMove:
    kind = data.get("kind")
    if kind not in ("in", "out"):
        raise ShiftsError("BAD_KIND", "Choose cash in or cash out.")
    amount = _wrap(clean_paise, data.get("amount_paise"), "The amount", allow_zero=False)
    reason = _wrap(clean_note, data.get("reason"), "The reason")
    with transaction.atomic():
        s = Shift.objects.select_for_update().filter(user_id=str(user.id), status="open").first()
        if s is None:
            raise ShiftsError("NO_SHIFT", "Open your shift first.", 409)
        m = CashMove.objects.create(shift=s, kind=kind, amount_paise=amount, reason=reason)
    conf.audit("shift.cash_moved", actor=user, target_type="shift", target_id=s.id, detail={"kind": kind, "amount_paise": amount, "reason": reason}, ip=ip)
    return m


def close(user, data: dict, ip: str = "") -> Shift:
    counted = _wrap(clean_paise, data.get("counted_paise"), "The cash you counted")
    with transaction.atomic():
        s = Shift.objects.select_for_update().filter(user_id=str(user.id), status="open").first()
        if s is None:
            raise ShiftsError("NO_SHIFT", "You have no open shift.", 409)
        now = timezone.now()
        f = _compute(s, now)
        diff = difference(counted, f["expected_paise"])
        note = _wrap(clean_note, data.get("note"), "The note", required=abs(diff) > get_settings()["note_over_paise"])
        s.status, s.closed_at, s.expected_paise, s.counted_paise, s.difference_paise = "closed", now, f["expected_paise"], counted, diff
        s.close_note, s.figures = note, f
        s.save()
    conf.audit("shift.closed", actor=user, target_type="shift", target_id=s.id,
               detail={"expected_paise": s.expected_paise, "counted_paise": counted, "difference_paise": diff, "note": note}, ip=ip)
    return s
