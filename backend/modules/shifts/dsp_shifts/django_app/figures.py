"""What happened at one person's till between two moments, worked out from the bills, payments and returns the other modules already keep.

Rules (all by the person who owns the shift):
- Bills made in the window count: cash bills in full, udhaar bills for the part paid now (counted as cash), UPI and card are listed apart.
- Bills of theirs that were cancelled in the window give their cash back (even if the bill was made earlier).
- Money a customer paid on their account (udhaar payments) in cash counts as cash taken.
- Returns they made in the window that were refunded in cash take cash out."""
from django.apps import apps
from django.db.models import Count, F, Q, Sum


def prepaid_expr():
    """The part of a bill paid from store credit or a gift card."""
    return F("wallet_paise") + F("gift_paise")


def _methods() -> dict:
    return {"cash": 0, "upi": 0, "card": 0}


def collect(user_id: str, email: str, start, end) -> dict:
    """end=None means 'until now'. Returns the sums in paise; no cash maths here (see core.expected_cash)."""
    from dsp_sales.django_app.models import Invoice
    made = Invoice.objects.filter(cashier_id=user_id, created_at__gte=start, **({"created_at__lte": end} if end else {}))
    sales, udhaar = _methods(), 0
    for method, total, credit, pre in made.values_list("pay_method", "total_paise", "credit_paise", prepaid_expr()):
        total -= pre                               # store credit and gift cards never touch the till
        if method == "credit":
            sales["cash"] += total - credit        # the part paid now over the counter (the page records it without a method: cash)
            udhaar += credit
        elif method in sales:
            sales[method] += total
    bills = made.aggregate(n=Count("id"), total=Sum("total_paise"))
    cancelled = Invoice.objects.filter(cashier_id=user_id, cancelled_at__gte=start, **({"cancelled_at__lte": end} if end else {}))
    gone = _methods()
    for method, total, credit, pre in cancelled.values_list("pay_method", "total_paise", "credit_paise", prepaid_expr()):
        total -= pre
        key = "cash" if method == "credit" else method
        if key in gone:
            gone[key] += total - credit if method == "credit" else total
    payments = _methods()
    if apps.is_installed("dsp_customers.django_app") and email:
        from dsp_customers.django_app.models import CreditEntry
        rows = CreditEntry.objects.filter(kind="payment", by=email, at__gte=start, **({"at__lte": end} if end else {}))
        for method, amount in rows.values_list("method", "amount_paise"):
            payments[method if method in payments else "cash"] += -amount
    refunds = _methods()
    gift_sold, gift_refunded = _methods(), _methods()
    if apps.is_installed("dsp_giftcards.django_app") and email:         # a gift card sold at the till is money taken; a cancelled card paid back is money out
        from dsp_giftcards.django_app.models import Entry
        window = {"at__gte": start, **({"at__lte": end} if end else {})}
        for method, amount in Entry.objects.filter(kind="issue", by=email, **window).values_list("method", "amount_paise"):
            gift_sold[method if method in gift_sold else "cash"] += amount
        for method, amount in Entry.objects.filter(kind="void", by=email, **window).exclude(method="").values_list("method", "amount_paise"):
            gift_refunded[method if method in gift_refunded else "cash"] += -amount
    returns_count = 0
    if apps.is_installed("dsp_returns.django_app"):
        from dsp_returns.django_app.models import SalesReturn
        rows = SalesReturn.objects.filter(actor_id=user_id, created_at__gte=start, **({"created_at__lte": end} if end else {}))
        returns_count = rows.count()
        for method, amount in rows.exclude(refund_paise=0).exclude(refund_method="credit").values_list("refund_method", "refund_paise"):
            refunds[method if method in refunds else "cash"] += amount
    prepaid = made.aggregate(w=Sum("wallet_paise"), g=Sum("gift_paise"))
    return {"bills": bills["n"] or 0, "bills_total_paise": bills["total"] or 0, "sales": sales, "udhaar_paise": udhaar, "cancelled": gone,
            "payments": payments, "refunds": refunds, "returns": returns_count, "wallet_paise": prepaid["w"] or 0, "gift_paise": prepaid["g"] or 0,
            "cancelled_count": cancelled.count(), "gift_sold": gift_sold, "gift_refunded": gift_refunded}
