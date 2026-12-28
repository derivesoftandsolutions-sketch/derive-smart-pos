"""Sending the period's bills to the shop's CA: settings, the reminder state, the zip, and the email."""
import csv
import datetime as dt
import io
import re
import urllib.parse
import zipfile

from django.conf import settings as dj
from django.core.mail import EmailMessage
from django.utils import timezone

from ..core.ca import REMIND_DAYS, document_lines, due_date, last_period, state_of
from ..core.pdf import text_pdf
from . import conf, exports, service
from .models import Setting
from .service import GstError

KEYS = ("ca_on", "ca_name", "ca_email", "ca_phone", "ca_day", "ca_auto", "ca_copy", "ca_sent_key", "ca_sent_at", "ca_error", "ca_try")
DEFAULTS = {"ca_on": "0", "ca_name": "", "ca_email": "", "ca_phone": "", "ca_day": "5", "ca_auto": "0", "ca_copy": "1", "ca_sent_key": "", "ca_sent_at": "", "ca_error": "", "ca_try": ""}
MAX_ZIP = 20 * 1024 * 1024                          # most mailboxes refuse more than 25 MB
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _vals() -> dict:
    return {**DEFAULTS, **dict(Setting.objects.filter(key__in=KEYS).values_list("key", "value"))}


def _put(**kw) -> None:
    for k, v in kw.items():
        Setting.objects.update_or_create(key=k, defaults={"value": str(v)})


def email_ready() -> bool:
    return "console" not in dj.EMAIL_BACKEND            # without a mail account the console backend only prints the mail


def _phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    return "91" + digits if len(digits) == 10 else digits


def get_config() -> dict:
    v = _vals()
    return {"on": v["ca_on"] == "1", "name": v["ca_name"], "email": v["ca_email"], "phone": v["ca_phone"], "day": int(v["ca_day"]), "auto": v["ca_auto"] == "1", "copy_me": v["ca_copy"] == "1",
            "email_ready": email_ready()}


def update_config(actor, data: dict, ip: str = "") -> dict:
    put: dict[str, str] = {}
    for src, key in (("on", "ca_on"), ("auto", "ca_auto"), ("copy_me", "ca_copy")):
        if src in data:
            if not isinstance(data[src], bool):
                raise GstError("BAD_VALUE", "On or off.")
            put[key] = "1" if data[src] else "0"
    if "name" in data:
        if not isinstance(data["name"], str) or len(data["name"].strip()) > 80:
            raise GstError("BAD_VALUE", "The CA's name is up to 80 letters.")
        put["ca_name"] = " ".join(data["name"].split())
    if "email" in data:
        e = str(data["email"] or "").strip()
        if e and (len(e) > 120 or not _EMAIL.fullmatch(e)):
            raise GstError("BAD_EMAIL", "That email address does not look right.")
        put["ca_email"] = e
    if "phone" in data:
        p = re.sub(r"[^\d+]", "", str(data["phone"] or ""))
        if p and not 10 <= len(p.lstrip("+")) <= 15:
            raise GstError("BAD_PHONE", "The WhatsApp number has 10 digits (or more with the country code).")
        put["ca_phone"] = p
    if "day" in data:
        d = data["day"]
        if isinstance(d, bool) or not isinstance(d, int) or not 1 <= d <= 28:
            raise GstError("BAD_DAY", "Choose a day from 1 to 28.")
        put["ca_day"] = str(d)
    new = {**_vals(), **put}
    if new["ca_on"] == "1" and not (new["ca_email"] or new["ca_phone"]):
        raise GstError("NEED_CONTACT", "Add your CA's email or WhatsApp number first.")
    if new["ca_auto"] == "1" and not new["ca_email"]:
        raise GstError("NEED_EMAIL", "Sending by itself needs your CA's email address.")
    _put(**put)
    if put:
        conf.audit("gst.ca_settings_changed", actor=actor, target_type="gst", detail={"changed": sorted(put)}, ip=ip)
    return get_config()


def status(today: dt.date | None = None, actor=None) -> dict:
    """The reminder: which period is due, when, and whether it went. With 'send by itself' on, the first look on or after the day sends it."""
    today = today or timezone.localdate()
    st = service.get_settings()
    cfg = get_config()
    per = last_period(today, st["filing"])
    due = due_date(per["to"], cfg["day"])
    v = _vals()
    sent = v["ca_sent_key"] == per["key"]
    state = state_of(today, due, sent) if cfg["on"] else "off"
    out = {"on": cfg["on"], "state": state, "period": {"from": per["from"].isoformat(), "to": per["to"].isoformat(), "key": per["key"], "label": per["label"]},
           "due": due.isoformat(), "days_left": (due - today).days, "remind_days": REMIND_DAYS, "sent_at": v["ca_sent_at"] if sent else "", "error": v["ca_error"], "email_ready": cfg["email_ready"],
           "ca_name": cfg["name"], "has_email": bool(cfg["email"]), "wa_url": wa_url(cfg, per, service_shop_name())}
    if cfg["on"] and cfg["auto"] and cfg["email"] and state in ("due", "overdue") and v["ca_try"] != f"{per['key']}|{today.isoformat()}":
        _put(ca_try=f"{per['key']}|{today.isoformat()}")           # one try a day, so a broken mail set-up is not hammered on every page load
        try:
            send(actor, per)
            return status(today)
        except GstError as exc:
            _put(ca_error=exc.message)
            out["error"] = exc.message
    return out


def service_shop_name() -> str:
    src = conf.source()
    return (src.shop().get("name") if src else "") or "our shop"


def wa_url(cfg: dict, per: dict, shop: str) -> str:
    if not cfg["phone"]:
        return ""
    text = f"Hello {cfg['name'] or ''}".strip() + f", the bills of {shop} for {per['label']} are attached (zip file)."
    return f"https://wa.me/{_phone(cfg['phone'])}?text={urllib.parse.quote(text)}"


def build_zip(a: dt.date, b: dt.date) -> tuple[bytes, dict]:
    """Every bill and credit note of the period as PDF, an index, and the GST tables as CSV."""
    src = conf.source()
    if src is None:
        raise GstError("NO_SOURCE", "GST is not connected to the billing data.", 500)
    docs = src.documents(a, b)
    rep = service.report(a.isoformat(), b.isoformat())
    buf = io.BytesIO()
    idx = io.StringIO()
    w = csv.writer(idx, lineterminator="\r\n")
    w.writerow(["Type", "Number", "Date", "Status", "Buyer", "Buyer GSTIN", "Place of supply", "Tax", "Total", "File"])
    counts = {"invoice": 0, "note": 0, "cancelled": 0}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for d in docs:
            folder = "credit-notes" if d["kind"] == "note" else "bills"
            name = f"{folder}/{re.sub(r'[^A-Za-z0-9._-]', '_', d['number'])}.pdf"
            z.writestr(name, text_pdf(document_lines(d), d["number"]))
            counts["note" if d["kind"] == "note" else "invoice"] += 1
            counts["cancelled"] += d.get("status") == "cancelled"
            cust = d.get("customer", {})
            w.writerow(["Credit note" if d["kind"] == "note" else "Invoice", d["number"], d["date"], d.get("status", "active"), exports._safe(cust.get("name", "")), cust.get("gstin", ""), d.get("pos", ""),
                        exports.rupees(d["tax_paise"]), exports.rupees(d["total_paise"]), name])
        z.writestr("bills-index.csv", idx.getvalue())
        buys = src.purchases(a, b) if hasattr(src, "purchases") else []
        pidx = io.StringIO()
        pw = csv.writer(pidx, lineterminator="\r\n")
        pw.writerow(["Our purchase no", "Supplier bill no", "Date", "Supplier", "Supplier GSTIN", "Taxable", "GST", "Total"])
        for p in buys:
            tax = sum(l["tax_paise"] for l in p["lines"])
            pw.writerow([p["number"], exports._safe(p.get("bill_no", "")), p["date"], exports._safe(p.get("name", "")), p.get("gstin", ""), exports.rupees(p["total_paise"] - tax), exports.rupees(tax), exports.rupees(p["total_paise"])])
        z.writestr("purchases-index.csv", pidx.getvalue())
        for t in exports.TABLES:
            z.writestr(f"gst/gstr1-{t}.csv", exports.table_csv(t, rep))
        n = rep["net"]
        z.writestr("README.txt", (f"{rep['shop']['name']}  GSTIN {rep['shop']['gstin'] or '-'}\nBills and credit notes from {a} to {b}\n\n"
                                  f"Bills: {counts['invoice']} (cancelled: {counts['cancelled']}, shown in the index but not in the GST files)\nCredit notes: {counts['note']}\n\n"
                                  f"Net taxable sales: {exports.rupees(n['taxable_paise'])}\nCGST: {exports.rupees(n['cgst_paise'])}  SGST: {exports.rupees(n['sgst_paise'])}  IGST: {exports.rupees(n['igst_paise'])}\n"
                                  f"Purchases: {len(buys)}  Input tax credit that can be claimed: {exports.rupees(rep['itc']['tax_paise'])}\n\n"
                                  "bills/ and credit-notes/ hold one PDF each. purchases-index.csv lists the purchases. gst/ holds the GSTR-1 style tables and the input tax credit as CSV files.\nMade by derive-pos from the shop's own bills; please check the totals before filing.\n"))
    data = buf.getvalue()
    return data, {"bills": counts["invoice"], "notes": counts["note"], "bytes": len(data)}


def send(actor, per: dict, ip: str = "") -> dict:
    """per: {from, to, key, label} as last_period gives it."""
    a, b = per["from"], per["to"]
    cfg = get_config()
    if not cfg["email"]:
        raise GstError("NEED_EMAIL", "Add your CA's email address first.")
    if not cfg["email_ready"]:
        raise GstError("NO_EMAIL_SETUP", "This computer cannot send email yet. Set EMAIL_HOST_USER and EMAIL_HOST_PASSWORD (a Gmail app password), or download the zip and send it yourself.", 409)
    data, info = build_zip(a, b)
    if info["bytes"] > MAX_ZIP:
        raise GstError("TOO_BIG", "The zip is too big to email. Download it and share it another way.", 413)
    src = conf.source()
    shop = src.shop()
    label = per["label"]
    body = (f"Dear {cfg['name'] or 'Sir/Madam'},\n\nPlease find attached the bills and credit notes of {shop.get('name') or 'our shop'} for {label} "
            f"({info['bills']} bills, {info['notes']} credit notes), with the GST tables as CSV files.\n\nRegards,\n{shop.get('name') or ''}\n")
    msg = EmailMessage(f"Bills for {label}: {shop.get('name') or 'shop'}", body, to=[cfg["email"]], cc=[shop["email"]] if cfg["copy_me"] and shop.get("email") else [],
                       reply_to=[shop["email"]] if shop.get("email") else [])
    msg.attach(f"bills-{a}-to-{b}.zip", data, "application/zip")
    try:
        msg.send()
    except Exception as exc:                                      # a wrong password or no internet: say it plainly, keep the bills
        _put(ca_error="Could not send the email: " + (str(exc)[:120] or "check your email set-up and internet."))
        raise GstError("SEND_FAILED", "Could not send the email. Check your internet and the email set-up, or download the zip and send it yourself.", 502) from None
    mark_sent(actor, per["key"], ip, how="email")
    return {"ok": True, **info}


def mark_sent(actor, key: str, ip: str = "", how: str = "manual") -> None:
    _put(ca_sent_key=key, ca_sent_at=timezone.now().isoformat(), ca_error="")
    conf.audit("gst.ca_sent", actor=actor, target_type="gst", target_id=key, detail={"how": how}, ip=ip)
