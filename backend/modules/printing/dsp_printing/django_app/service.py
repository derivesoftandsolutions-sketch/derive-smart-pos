"""Printing: settings, building the receipt, sending it, remembering what was printed."""
from django.db import transaction

from ..core import CUTS, DRAWERS, TRANSPORTS, WIDTH_CHARS, cut_only, drawer_only, receipt_rows, slip_rows, test_rows, to_escpos, to_text
from . import conf, transport
from .models import PrintLog, Setting
from .transport import PrintError

DEFAULTS = {"paper_width": "80", "transport": "auto", "usb_path": "", "cups_name": "", "net_host": "", "net_port": "9100",
            "auto_print": "0", "open_drawer": "1", "drawer_pins": "both", "cut": "1", "copies": "1", "qr": "0", "cut_mode": "full", "feed_lines": "6"}
FLAGS = ("auto_print", "open_drawer", "cut", "qr")


class PrintingError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.values_list("key", "value"))}
    out = {"paper_width": int(m["paper_width"]), "transport": m["transport"], "usb_path": m["usb_path"], "cups_name": m["cups_name"],
           "net_host": m["net_host"], "net_port": int(m["net_port"]), "drawer_pins": m["drawer_pins"], "copies": int(m["copies"]), "cut_mode": m["cut_mode"], "feed_lines": int(m["feed_lines"])}
    out.update({f: m[f] == "1" for f in FLAGS})
    out["chars_per_line"] = WIDTH_CHARS[out["paper_width"]]
    return out


def update_settings(actor, data: dict, ip: str = "") -> dict:
    before = get_settings()
    new: dict[str, str] = {}
    for key, value in data.items():
        if key in FLAGS:
            if not isinstance(value, bool):
                raise PrintingError("BAD_SETTING", "That option is on or off.")
            new[key] = "1" if value else "0"
        elif key == "paper_width":
            if value not in (58, 80):
                raise PrintingError("BAD_SETTING", "Paper is 58 mm or 80 mm wide.")
            new[key] = str(value)
        elif key == "transport":
            if value not in TRANSPORTS:
                raise PrintingError("BAD_SETTING", "Choose how the printer is connected.")
            new[key] = value
        elif key == "usb_path":
            if not isinstance(value, str) or (value and not transport.USB_PATTERN.match(value)):
                raise PrintingError("BAD_SETTING", "Choose a USB printer from the list.")
            new[key] = value
        elif key == "cups_name":
            if not isinstance(value, str) or (value and not transport.QUEUE_PATTERN.match(value)):
                raise PrintingError("BAD_SETTING", "A print queue name has letters, digits, dots, dashes or underscores.")
            new[key] = value
        elif key == "net_host":
            if not isinstance(value, str) or (value and not transport.HOST_PATTERN.match(value)):
                raise PrintingError("BAD_SETTING", "Type the printer's address, like 192.168.1.50.")
            new[key] = value
        elif key == "net_port":
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 65535:
                raise PrintingError("BAD_SETTING", "The port is a number from 1 to 65535.")
            new[key] = str(value)
        elif key == "drawer_pins":
            if value not in DRAWERS:
                raise PrintingError("BAD_SETTING", "Choose how the cash drawer is opened.")
            new[key] = value
        elif key == "cut_mode":
            if value not in CUTS:
                raise PrintingError("BAD_SETTING", "Choose one of the cutting methods in the list.")
            new[key] = value
        elif key == "feed_lines":
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 15:
                raise PrintingError("BAD_SETTING", "Blank lines before the cut: a number from 0 to 15.")
            new[key] = str(value)
        elif key == "copies":
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
                raise PrintingError("BAD_SETTING", "Copies is from 1 to 5.")
            new[key] = str(value)
        else:
            raise PrintingError("BAD_SETTING", "That setting does not exist.")
    with transaction.atomic():
        for key, value in new.items():
            Setting.objects.update_or_create(key=key, defaults={"value": value})
    after = get_settings()
    changes = {k: [before[k], after[k]] for k in after if k != "chars_per_line" and before[k] != after[k]}
    if changes:
        conf.audit("printing.settings_changed", actor=actor, target_type="printing", target_id="printing", detail=changes, ip=ip)
    return after


def devices() -> dict:
    return {"usb": transport.usb_devices(), "cups": transport.cups_printers(), **transport.detect()}


def _log(kind: str, ok: bool, message: str, actor, invoice: dict | None = None) -> None:
    PrintLog.objects.create(kind=kind, ok=ok, message=message[:300], by=getattr(actor, "email", "") or "",
                            invoice_id=invoice["id"] if invoice else "", number=invoice["number"] if invoice else "")


def was_printed(invoice_id: str) -> bool:
    return PrintLog.objects.filter(kind="receipt", invoice_id=invoice_id, ok=True).exists()


def preview(inv: dict) -> dict:
    s = get_settings()
    rows = receipt_rows(inv, s["chars_per_line"], duplicate=was_printed(inv["id"]), qr=s["qr"])
    return {"text": to_text(rows, s["chars_per_line"]), "width": s["chars_per_line"], "duplicate": was_printed(inv["id"])}


def _run(kind: str, data: bytes, actor, ok_message: str, invoice: dict | None = None) -> str:
    try:
        where = transport.send(get_settings(), data)
    except PrintError as exc:
        _log(kind, False, exc.message, actor, invoice)
        raise PrintingError(exc.code, exc.message, 502) from None
    _log(kind, True, where, actor, invoice)
    return f"{ok_message} ({where})"


def print_receipt(actor, inv: dict, ip: str = "") -> dict:
    s = get_settings()
    dup = was_printed(inv["id"])
    rows = receipt_rows(inv, s["chars_per_line"], duplicate=dup, qr=s["qr"])
    drawer = s["drawer_pins"] if s["open_drawer"] and inv.get("pay_method") == "cash" and inv.get("status") == "active" and not dup else ""
    cutting = {"cut": s["cut"], "cut_mode": s["cut_mode"], "feed": s["feed_lines"]}
    one = to_escpos(rows, s["chars_per_line"], drawer=drawer, **cutting)
    # copies after the first are marked as duplicates and never open the drawer again
    extra = to_escpos(receipt_rows(inv, s["chars_per_line"], duplicate=True, qr=s["qr"]), s["chars_per_line"], **cutting)
    message = _run("receipt", one + extra * (s["copies"] - 1), actor, "Receipt printed", inv)
    conf.audit("invoice.printed", actor=actor, target_type="invoice", target_id=inv["id"], detail={"number": inv["number"], "duplicate": dup}, ip=ip)
    return {"message": message, "duplicate": dup}


def print_test(actor, ip: str = "") -> dict:
    s = get_settings()
    data = to_escpos(test_rows(s["chars_per_line"], s["paper_width"]), s["chars_per_line"], cut=s["cut"], cut_mode=s["cut_mode"], feed=s["feed_lines"])
    return {"message": _run("test", data, actor, "Test page sent")}


def print_slip(actor, data: dict, ip: str = "") -> dict:
    s = get_settings()
    try:
        rows = slip_rows(data.get("title") or "Slip", data.get("items"), s["chars_per_line"])
    except ValueError as exc:
        raise PrintingError("BAD_SLIP", str(exc)) from None
    out = to_escpos(rows, s["chars_per_line"], cut=s["cut"], cut_mode=s["cut_mode"], feed=s["feed_lines"])
    return {"message": _run("slip", out, actor, "Slip printed")}


def open_drawer(actor, ip: str = "") -> dict:
    return {"message": _run("drawer", drawer_only(get_settings()["drawer_pins"]), actor, "Cash drawer opened")}


def test_cut(actor, mode: str = "", ip: str = "") -> dict:
    """Feed and cut with the saved method, or with `mode` to try another one before saving it."""
    s = get_settings()
    mode = mode or s["cut_mode"]
    if mode not in CUTS:
        raise PrintingError("BAD_SETTING", "Choose one of the cutting methods in the list.")
    return {"message": _run("test", cut_only(mode, s["feed_lines"]), actor, f"Cut sent ({mode.replace('_', ' ')})")}
