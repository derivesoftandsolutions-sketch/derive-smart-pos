from django.db import transaction

from ..core import RuleError, clean_month, clean_sheet, empty_sheet
from . import conf
from .models import ExpenseSheet


class ExpensesError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def effective_sheet(month: str) -> tuple[dict, str | None]:
    """(the sheet that applies to `month`, the month it was entered for). Nothing entered yet: (empty, None)."""
    row = ExpenseSheet.objects.filter(month__lte=month).order_by("-month").first()
    return ({**empty_sheet(), **row.data}, row.month) if row else (empty_sheet(), None)


def get_sheet(month: str) -> dict:
    try:
        month = clean_month(month)
    except RuleError as exc:
        raise ExpensesError(exc.code, exc.message) from None
    sheet, source = effective_sheet(month)
    return {"month": month, "sheet": sheet, "source_month": source, "saved": source == month}


def save_sheet(actor, month: str, data, ip: str = "") -> dict:
    try:
        month = clean_month(month)
        clean = clean_sheet(data)
    except RuleError as exc:
        raise ExpensesError(exc.code, exc.message) from None
    with transaction.atomic():
        before = ExpenseSheet.objects.filter(month=month).first()
        ExpenseSheet.objects.update_or_create(month=month, defaults={"data": clean, "updated_by": getattr(actor, "email", "") or ""})
    conf.audit("expenses.saved", actor=actor, target_type="expenses", target_id=month, detail={"before": before.data if before else None, "after": clean}, ip=ip)
    return get_sheet(month)
