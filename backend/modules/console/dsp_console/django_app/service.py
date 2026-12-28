import json
import secrets
from datetime import date, datetime, timedelta

from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Max, Q, Sum
from django.utils import timezone

from dsp_console.core import DEFAULT_GRACE, FEATURES, STATES, add_months, clean_features, clean_key, new_key, period_end, shop_state

from . import conf, signing
from .models import Notice, NoticeState, Payment, Plan, Setting, Shop, Subscription


class ConsoleError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _today() -> date:
    return timezone.localdate()


def _text(v, limit: int, name: str, required: bool = False) -> str:
    t = " ".join(str(v or "").split())[:limit]
    if required and not t:
        raise ConsoleError("MISSING", f"{name}: type something.")
    return t


def _date(v, name: str) -> date:
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise ConsoleError("BAD_DATE", f"{name}: a date like 2026-12-31.") from None


# ---- settings ----
def grace_days() -> int:
    row = Setting.objects.filter(pk="grace_days").first()
    try:
        return max(0, min(60, int(row.value))) if row else DEFAULT_GRACE
    except ValueError:
        return DEFAULT_GRACE


def get_settings() -> dict:
    return {"grace_days": grace_days(), "public_key": signing.public_key(), "features": [{"key": k, "label": v} for k, v in FEATURES.items()]}


def update_settings(actor, data: dict, ip: str = "") -> dict:
    if "grace_days" in data:
        g = data["grace_days"]
        if isinstance(g, bool) or not isinstance(g, int) or not 0 <= g <= 60:
            raise ConsoleError("BAD_VALUE", "Grace days: a number from 0 to 60.")
        Setting.objects.update_or_create(key="grace_days", defaults={"value": str(g)})
        conf.audit("console.settings", actor=actor, detail={"grace_days": g}, ip=ip)
    return get_settings()


# ---- plans ----
STARTERS = (("basic", "Basic", []), ("standard", "Standard", ["customers", "purchases", "expenses", "reports", "offers"]), ("pro", "Pro", list(FEATURES)))


def plan_dict(p: Plan) -> dict:
    return {"id": p.pk, "code": p.code, "name": p.name, "price_paise": p.price_paise, "months": p.months, "features": json.loads(p.features), "is_active": p.is_active,
            "shops": Subscription.objects.filter(plan=p, cancelled=False, starts_on__lte=_today(), ends_on__gte=_today()).values("shop").distinct().count()}


def list_plans() -> list[dict]:
    if not Plan.objects.exists():          # three starting plans, prices left at 0 for the developer to set
        for i, (code, name, feats) in enumerate(STARTERS):
            Plan.objects.create(code=code, name=name, features=json.dumps(feats), sort=i)
    return [plan_dict(p) for p in Plan.objects.order_by("sort", "id")]


def _plan_fields(data: dict, current: Plan | None = None) -> dict:
    out = {}
    if "name" in data or current is None:
        out["name"] = _text(data.get("name"), 60, "Plan name", True)
    if "price_paise" in data or current is None:
        p = data.get("price_paise", 0)
        if isinstance(p, bool) or not isinstance(p, int) or not 0 <= p <= 10_000_000_00:
            raise ConsoleError("BAD_PRICE", "Price: an amount in paise (0 or more).")
        out["price_paise"] = p
    if "months" in data or current is None:
        m = data.get("months", 12)
        if isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 60:
            raise ConsoleError("BAD_MONTHS", "Months: from 1 to 60.")
        out["months"] = m
    if "features" in data or current is None:
        out["features"] = json.dumps(clean_features(data.get("features", [])))
    if "is_active" in data:
        out["is_active"] = bool(data["is_active"])
    return out


def create_plan(actor, data: dict, ip: str = "") -> Plan:
    code = _text(data.get("code"), 24, "Plan code", True).lower().replace(" ", "-")
    if not code.replace("-", "").isalnum() or Plan.objects.filter(code=code).exists():
        raise ConsoleError("BAD_CODE", "Plan code: letters and numbers, and not used before.")
    p = Plan.objects.create(code=code, sort=Plan.objects.count(), **_plan_fields(data))
    conf.audit("console.plan_created", actor=actor, target_type="plan", target_id=p.pk, detail={"code": code}, ip=ip)
    return p


def update_plan(actor, pk, data: dict, ip: str = "") -> Plan:
    p = Plan.objects.filter(pk=pk).first()
    if p is None:
        raise ConsoleError("NOT_FOUND", "No such plan.", 404)
    for k, v in _plan_fields(data, p).items():
        setattr(p, k, v)
    p.save()
    conf.audit("console.plan_changed", actor=actor, target_type="plan", target_id=p.pk, detail={"code": p.code}, ip=ip)
    return p


# ---- shops ----
def _current(shop: Shop, today: date | None = None) -> Subscription | None:
    """The subscription that covers today; failing that, the one that ended last (or starts next)."""
    today = today or _today()
    subs = list(shop.subscriptions.filter(cancelled=False).select_related("plan").order_by("-ends_on", "-id"))
    for s in subs:
        if s.starts_on <= today <= s.ends_on:
            return s
    return subs[0] if subs else None


def _valid_until(shop: Shop, cur: Subscription) -> date:
    """The end of this plan, counting renewals of the same plan that follow straight after."""
    end = cur.ends_on
    while True:
        nxt = shop.subscriptions.filter(cancelled=False, plan=cur.plan, starts_on__lte=end + timedelta(days=1), ends_on__gt=end).order_by("-ends_on").first()
        if nxt is None:
            return end
        end = nxt.ends_on


def _features_of(cur: Subscription | None) -> list[str]:
    if cur is None:
        return []
    return clean_features(json.loads(cur.plan.features) + json.loads(cur.extra_features))


def shop_dict(s: Shop, detail: bool = False) -> dict:
    today, g = _today(), grace_days()
    cur = _current(s, today)
    end = _valid_until(s, cur) if cur else None
    st = shop_state(end, today, g, s.suspended)
    try:
        stats = json.loads(s.stats)
    except ValueError:
        stats = {}
    d = {"id": str(s.id), "name": s.name, "owner_name": s.owner_name, "phone": s.phone, "email": s.email, "city": s.city, "note": s.note, "state": st,
         "plan": cur.plan.name if cur else "", "plan_code": cur.plan.code if cur else "", "starts_on": cur.starts_on.isoformat() if cur else None,
         "ends_on": end.isoformat() if end else None, "days_left": (end - today).days if end else None, "suspended": s.suspended, "archived": s.archived,
         "activation_key": s.activation_key, "bound": bool(s.install_id), "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
         "app_version": s.app_version, "stats": stats, "created_at": s.created_at.isoformat(),
         "paid_paise": s.payments.aggregate(t=Sum("amount_paise"))["t"] or 0}
    if detail:
        d["subscriptions"] = [{"id": x.pk, "plan": x.plan.name, "starts_on": x.starts_on.isoformat(), "ends_on": x.ends_on.isoformat(), "cancelled": x.cancelled, "note": x.note,
                               "extra_features": json.loads(x.extra_features)} for x in s.subscriptions.select_related("plan").order_by("-starts_on", "-id")]
        d["payments"] = [payment_dict(p) for p in s.payments.order_by("-paid_on", "-id")]
        d["features"] = _features_of(cur) if st != "suspended" else []
        d["notices"] = [{"id": ns.notice_id, "title": ns.notice.title, "delivered_at": ns.delivered_at.isoformat() if ns.delivered_at else None,
                         "read_at": ns.read_at.isoformat() if ns.read_at else None} for ns in NoticeState.objects.filter(shop=s).select_related("notice").order_by("-id")[:20]]
    return d


def payment_dict(p: Payment) -> dict:
    return {"id": p.pk, "amount_paise": p.amount_paise, "method": p.method, "reference": p.reference, "paid_on": p.paid_on.isoformat(), "note": p.note, "recorded_by": p.recorded_by,
            "subscription_id": p.subscription_id}


def list_shops(q: str = "", state: str = "", archived: bool = False) -> list[dict]:
    qs = Shop.objects.filter(archived=archived).order_by("-created_at")
    if q.strip():
        t = q.strip()
        qs = qs.filter(Q(name__icontains=t) | Q(owner_name__icontains=t) | Q(phone__icontains=t) | Q(city__icontains=t) | Q(email__icontains=t) | Q(activation_key__icontains=t))
    rows = [shop_dict(s) for s in qs[:500]]
    return [r for r in rows if not state or r["state"] == state]


def _shop(pk) -> Shop:
    try:
        s = Shop.objects.filter(pk=pk).first()
    except (ValueError, TypeError):
        s = None
    if s is None:
        raise ConsoleError("NOT_FOUND", "No such shop.", 404)
    return s


def get_shop(pk) -> dict:
    return shop_dict(_shop(pk), detail=True)


def _shop_fields(data: dict) -> dict:
    out = {}
    if "name" in data:
        out["name"] = _text(data["name"], 100, "Shop name", True)
    for k, n in (("owner_name", 80), ("phone", 20), ("email", 120), ("city", 60), ("note", 300)):
        if k in data:
            out[k] = _text(data[k], n, k)
    return out


def create_shop(actor, data: dict, ip: str = "") -> Shop:
    fields = _shop_fields({**data, "name": data.get("name")})
    for _ in range(20):
        key = new_key(secrets.choice)
        if not Shop.objects.filter(activation_key=key).exists():
            break
    s = Shop.objects.create(activation_key=key, **fields)
    conf.audit("console.shop_created", actor=actor, target_type="shop", target_id=s.pk, detail={"name": s.name}, ip=ip)
    return s


def update_shop(actor, pk, data: dict, ip: str = "") -> Shop:
    s = _shop(pk)
    for k, v in _shop_fields(data).items():
        setattr(s, k, v)
    if "archived" in data:
        s.archived = bool(data["archived"])
    s.save()
    conf.audit("console.shop_changed", actor=actor, target_type="shop", target_id=s.pk, ip=ip)
    return s


def set_suspended(actor, pk, on: bool, ip: str = "") -> Shop:
    s = _shop(pk)
    s.suspended = on
    s.save(update_fields=["suspended"])
    conf.audit("console.suspend" if on else "console.resume", actor=actor, target_type="shop", target_id=s.pk, ip=ip)
    return s


def unbind(actor, pk, ip: str = "") -> Shop:
    """The shop is moving to another computer: the key may be used there."""
    s = _shop(pk)
    s.install_id, s.bound_at = "", None
    s.save(update_fields=["install_id", "bound_at"])
    conf.audit("console.unbind", actor=actor, target_type="shop", target_id=s.pk, ip=ip)
    return s


# ---- subscriptions and payments ----
def _pay(actor, shop: Shop, sub: Subscription | None, data: dict) -> Payment | None:
    amount = data.get("amount_paise")
    if amount in (None, "", 0):
        return None
    if isinstance(amount, bool) or not isinstance(amount, int) or not 0 < amount <= 10_000_000_00:
        raise ConsoleError("BAD_AMOUNT", "Amount received: in paise, more than 0.")
    method = data.get("method", "upi")
    if method not in ("cash", "upi", "card", "bank", "other"):
        raise ConsoleError("BAD_METHOD", "Paid by: cash, UPI, card, bank or other.")
    paid_on = _date(data["paid_on"], "Paid on") if data.get("paid_on") else _today()
    return Payment.objects.create(shop=shop, subscription=sub, amount_paise=amount, method=method, reference=_text(data.get("reference"), 60, "Reference"), paid_on=paid_on,
                                  note=_text(data.get("note"), 200, "Note"), recorded_by=getattr(actor, "display_name", "")[:80])


def subscribe(actor, pk, data: dict, ip: str = "") -> Subscription:
    """Give the shop a plan. when="after" (renewal, the default) starts after what it already has; when="now" starts today and cuts the old one short."""
    s = _shop(pk)
    plan = Plan.objects.filter(pk=data.get("plan_id")).first() if isinstance(data.get("plan_id"), int) else Plan.objects.filter(code=str(data.get("plan", ""))).first()
    if plan is None:
        raise ConsoleError("BAD_PLAN", "Choose a plan.")
    today = _today()
    cur = _current(s, today)
    after = data.get("when", "after") != "now"
    start = _date(data["starts_on"], "Starts on") if data.get("starts_on") else (max(today, cur.ends_on + timedelta(days=1)) if (after and cur and cur.ends_on >= today) else today)
    months = data.get("months", plan.months)
    if isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= 60:
        raise ConsoleError("BAD_MONTHS", "Months: from 1 to 60.")
    end = _date(data["ends_on"], "Ends on") if data.get("ends_on") else period_end(start, months)
    if end < start:
        raise ConsoleError("BAD_DATE", "The end date is before the start date.")
    extra = clean_features(data.get("extra_features", []))
    with transaction.atomic():
        if not after and cur and cur.starts_on <= today <= cur.ends_on:
            if cur.starts_on >= start:
                cur.cancelled = True
            else:
                cur.ends_on = start - timedelta(days=1)
            cur.save()
        sub = Subscription.objects.create(shop=s, plan=plan, starts_on=start, ends_on=end, extra_features=json.dumps(extra), note=_text(data.get("note"), 200, "Note"))
        _pay(actor, s, sub, data)
    conf.audit("console.subscribe", actor=actor, target_type="shop", target_id=s.pk, detail={"plan": plan.code, "from": start.isoformat(), "to": end.isoformat()}, ip=ip)
    return sub


def cancel_subscription(actor, pk, sub_id, ip: str = "") -> Subscription:
    sub = Subscription.objects.filter(pk=sub_id, shop_id=pk).first()
    if sub is None:
        raise ConsoleError("NOT_FOUND", "No such subscription.", 404)
    sub.cancelled = True
    sub.save(update_fields=["cancelled"])
    conf.audit("console.sub_cancelled", actor=actor, target_type="shop", target_id=pk, detail={"sub": sub.pk}, ip=ip)
    return sub


def record_payment(actor, pk, data: dict, ip: str = "") -> Payment:
    s = _shop(pk)
    p = _pay(actor, s, None, {**data, "amount_paise": data.get("amount_paise")})
    if p is None:
        raise ConsoleError("BAD_AMOUNT", "Amount received: in paise, more than 0.")
    conf.audit("console.payment", actor=actor, target_type="shop", target_id=s.pk, detail={"amount_paise": p.amount_paise}, ip=ip)
    return p


# ---- notices ----
def _applies(n: Notice, shop: Shop, state: str) -> bool:
    if n.audience == "all":
        return True
    if n.audience == "plan":
        cur = _current(shop)
        return bool(cur and cur.plan.code == n.audience_value)
    if n.audience == "state":
        return state == n.audience_value
    try:
        return str(shop.id) in json.loads(n.audience_value or "[]")
    except ValueError:
        return False


def _live_notices():
    today = _today()
    return Notice.objects.filter(ended=False).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))


def notice_dict(n: Notice) -> dict:
    shops = [s for s in Shop.objects.filter(archived=False)]
    states = {s.id: shop_dict(s)["state"] for s in shops} if n.audience == "state" else {}
    targets = [s for s in shops if _applies(n, s, states.get(s.id, ""))]
    ids = [s.id for s in targets]
    rows = NoticeState.objects.filter(notice=n, shop_id__in=ids)
    return {"id": n.pk, "title": n.title, "body": n.body, "kind": n.kind, "audience": n.audience, "audience_value": n.audience_value, "expires_on": n.expires_on.isoformat() if n.expires_on else None,
            "ended": n.ended, "created_at": n.created_at.isoformat(), "created_by": n.created_by, "targets": len(ids),
            "delivered": rows.exclude(delivered_at=None).count(), "read": rows.exclude(read_at=None).count()}


def list_notices() -> list[dict]:
    return [notice_dict(n) for n in Notice.objects.order_by("-id")[:60]]


def create_notice(actor, data: dict, ip: str = "") -> Notice:
    title, body = _text(data.get("title"), 80, "Title", True), str(data.get("body") or "").strip()[:2000]
    if not body:
        raise ConsoleError("MISSING", "Message: type something.")
    kind = data.get("kind", "info")
    if kind not in ("info", "renewal", "offer", "maintenance"):
        raise ConsoleError("BAD_KIND", "Choose a kind of message.")
    aud, val = data.get("audience", "all"), ""
    if aud == "plan":
        val = str(data.get("plan", ""))
        if not Plan.objects.filter(code=val).exists():
            raise ConsoleError("BAD_PLAN", "Choose a plan.")
    elif aud == "state":
        val = str(data.get("state", ""))
        if val not in STATES:
            raise ConsoleError("BAD_STATE", "Choose who should get it.")
    elif aud == "shops":
        ids = [str(i) for i in (data.get("shop_ids") or [])]
        known = {str(i) for i in Shop.objects.filter(pk__in=ids).values_list("pk", flat=True)} if ids else set()
        if not known:
            raise ConsoleError("NO_ONE", "Choose at least one shop.")
        val = json.dumps(sorted(known))
    elif aud != "all":
        raise ConsoleError("BAD_AUDIENCE", "Choose who should get it.")
    exp = _date(data["expires_on"], "Show until") if data.get("expires_on") else None
    n = Notice.objects.create(title=title, body=body, kind=kind, audience=aud, audience_value=val, expires_on=exp, created_by=getattr(actor, "display_name", "")[:80])
    conf.audit("console.notice", actor=actor, target_type="notice", target_id=n.pk, detail={"audience": aud, "title": title}, ip=ip)
    return n


def end_notice(actor, pk, ip: str = "") -> Notice:
    n = Notice.objects.filter(pk=pk).first()
    if n is None:
        raise ConsoleError("NOT_FOUND", "No such message.", 404)
    n.ended = True
    n.save(update_fields=["ended"])
    conf.audit("console.notice_ended", actor=actor, target_type="notice", target_id=n.pk, ip=ip)
    return n


def suggest(pk) -> dict:
    """A ready-written message about this shop's subscription, for the developer to edit and send."""
    s = _shop(pk)
    d = shop_dict(s)
    name = d["owner_name"] or "there"
    if d["state"] == "suspended":
        return {"title": "Your subscription is paused", "kind": "renewal", "body": f"Hello {name}, your Derive POS subscription is paused. Please contact us to start it again."}
    if d["state"] in ("expiring", "active") and d["ends_on"]:
        return {"title": "Your subscription ends soon" if d["state"] == "expiring" else "Your subscription", "kind": "renewal",
                "body": f"Hello {name}, your {d['plan']} plan is valid until {d['ends_on']} ({d['days_left']} days left). Please renew before then so all your features keep working."}
    if d["state"] in ("grace", "expired") and d["ends_on"]:
        return {"title": "Your subscription has ended", "kind": "renewal", "body": f"Hello {name}, your {d['plan']} plan ended on {d['ends_on']}. Please renew now to get your features back."}
    return {"title": "Welcome to Derive POS", "kind": "info", "body": f"Hello {name}, thank you for choosing Derive POS. Tell us if you need any help."}


# ---- numbers for the developer ----
def stats() -> dict:
    today = _today()
    shops = list(Shop.objects.filter(archived=False))
    rows = [shop_dict(s) for s in shops]
    by_state = {k: 0 for k in STATES}
    for r in rows:
        by_state[r["state"]] += 1
    month, year = today.replace(day=1), today.replace(month=1, day=1)
    pay = Payment.objects
    total = lambda qs: qs.aggregate(t=Sum("amount_paise"))["t"] or 0
    plans: dict[str, int] = {}
    for r in rows:
        if r["state"] in ("active", "expiring", "grace"):
            plans[r["plan"]] = plans.get(r["plan"], 0) + 1
    months = []
    for i in range(5, -1, -1):
        first = add_months(month, -i)
        nxt = add_months(first, 1)
        months.append({"month": first.strftime("%b %Y"), "new_shops": Shop.objects.filter(created_at__date__gte=first, created_at__date__lt=nxt).count(),
                       "revenue_paise": total(pay.filter(paid_on__gte=first, paid_on__lt=nxt))})
    seen_cut = timezone.now() - timedelta(days=7)
    return {"shops": len(rows), "by_state": by_state, "paying": by_state["active"] + by_state["expiring"] + by_state["grace"],
            "expiring_30": sum(1 for r in rows if r["ends_on"] and r["state"] in ("active", "expiring") and 0 <= r["days_left"] <= 30),
            "never_connected": sum(1 for s in shops if s.last_seen_at is None), "not_seen_7d": sum(1 for s in shops if s.last_seen_at and s.last_seen_at < seen_cut),
            "revenue": {"month_paise": total(pay.filter(paid_on__gte=month)), "year_paise": total(pay.filter(paid_on__gte=year)), "all_paise": total(pay.all())},
            "plans": [{"plan": k, "shops": v} for k, v in sorted(plans.items(), key=lambda kv: -kv[1])], "months": months,
            "busiest": sorted([{"id": r["id"], "name": r["name"], "bills_30d": r["stats"].get("bills_30d", 0)} for r in rows if r["stats"].get("bills_30d")], key=lambda x: -x["bills_30d"])[:5]}


# ---- what a shop's POS calls ----
def _licence(shop: Shop, install_id: str) -> dict:
    today = _today()
    cur = _current(shop, today)
    end = _valid_until(shop, cur) if cur else None
    payload = {"v": 1, "shop_id": str(shop.id), "install_id": install_id, "name": shop.name, "issued_at": timezone.now().isoformat(timespec="seconds"), "grace_days": grace_days(),
               "status": "suspended" if shop.suspended else ("active" if cur else "none"), "plan": cur.plan.code if cur else "", "plan_name": cur.plan.name if cur else "",
               "features": [] if shop.suspended else _features_of(cur), "valid_until": end.isoformat() if end else ""}
    return {"payload": payload, "signature": signing.sign(payload)}


def _throttle(kind: str, who: str, limit: int, seconds: int) -> None:
    key = f"console-{kind}-{who}"
    n = (cache.get(key) or 0) + 1
    cache.set(key, n, seconds)
    if n > limit:
        raise ConsoleError("SLOW_DOWN", "Too many requests. Try again later.", 429)


def sync(data: dict, ip: str = "") -> dict:
    _throttle("ip", ip or "?", 120, 3600)
    key = clean_key(data.get("key", ""))
    install = _text(data.get("install_id"), 40, "install")
    shop = Shop.objects.filter(activation_key=key, archived=False).first() if key else None
    if shop is None or not install:
        _throttle("miss", ip or "?", 8, 600)
        raise ConsoleError("BAD_KEY", "This activation key is not recognised. Check it and try again.", 404)
    if shop.install_id and shop.install_id != install:
        raise ConsoleError("IN_USE", "This key is already used on another computer. Ask Derive support to move it.", 409)
    now = timezone.now()
    shop.install_id, shop.bound_at = install, shop.bound_at or now
    shop.last_seen_at = now
    shop.app_version = _text(data.get("version"), 20, "version")
    st = data.get("stats")
    if isinstance(st, dict):
        shop.stats = json.dumps({k: v for k, v in st.items() if isinstance(v, (int, str)) and len(str(k)) < 30 and len(str(v)) < 60})
    shop.save()
    for nid in [i for i in (data.get("read") or []) if isinstance(i, int)][:200]:
        NoticeState.objects.filter(notice_id=nid, shop=shop, read_at=None).update(read_at=now)
    state = shop_dict(shop)["state"]
    out = []
    for n in _live_notices().order_by("-id")[:30]:
        if not _applies(n, shop, state):
            continue
        ns, _ = NoticeState.objects.get_or_create(notice=n, shop=shop)
        if ns.delivered_at is None:
            ns.delivered_at = now
            ns.save(update_fields=["delivered_at"])
        out.append({"id": n.pk, "title": n.title, "body": n.body, "kind": n.kind, "created_at": n.created_at.isoformat(), "expires_on": n.expires_on.isoformat() if n.expires_on else None})
    return {"licence": _licence(shop, install), "notices": out}
