"""ESC/POS commands and the receipt layout. Pure Python: no printer, no Django.

The receipt is laid out ONCE as a list of rows (`receipt_rows`). Two renderers turn the same rows into the printer's bytes (`to_escpos`) and into plain
text for the on-screen preview (`to_text`), so what the cashier sees is what the printer prints. Text is plain ASCII (the printer's default code
page cannot print the rupee sign or Hindi), so Rs. is used for money."""
import textwrap
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime

ESC, GS = b"\x1b", b"\x1d"
INIT = ESC + b"@"
CODE_PAGE_PC437 = ESC + b"t\x00"
ALIGN = {"left": ESC + b"a\x00", "center": ESC + b"a\x01", "right": ESC + b"a\x02"}
BOLD_ON, BOLD_OFF = ESC + b"E\x01", ESC + b"E\x00"
SIZE_NORMAL, SIZE_TALL, SIZE_BIG = GS + b"!\x00", GS + b"!\x01", GS + b"!\x11"
CUTS = {                                   # printers differ: one that ignores the first kind of cut command may obey another
    "full": GS + b"V\x00",                 # cut right through (GS V 0): the most widely obeyed
    "partial": GS + b"V\x01",              # cut leaving a small hinge (GS V 1)
    "feed_cut": GS + b"VB\x00",            # feed to the cutter, then cut (GS V 66 0): some cheap printers ignore it
    "esc_i": ESC + b"i",                    # older Epson style, full cut
    "esc_m": ESC + b"m",                    # older Epson style, partial cut
}
CUT = CUTS["feed_cut"]
DRAWER_DLE = b"\x10\x14\x01\x00\x01"     # DLE DC4 1 0 1: for printers that do not obey ESC p
DRAWER_PIN2 = ESC + b"p\x00\x19\xfa"  # pulse pin 2 (most drawers)
DRAWER_PIN5 = ESC + b"p\x01\x19\xfa"  # pulse pin 5 (some drawers)

WIDTH_CHARS = {80: 48, 58: 32}  # characters per line at the default font


def ascii_safe(text: str) -> str:
    """The rupee sign becomes Rs.; accents are dropped; anything else the printer cannot print becomes ?."""
    text = str(text).replace("₹", "Rs.")
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    if len(plain) < len(unicodedata.normalize("NFKD", text).replace("̀", "")) and not plain.strip():
        return "?" * min(len(text), 20)
    return "".join(ch if ch >= " " or ch == "\n" else " " for ch in plain)


def money(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    paise = abs(paise)
    return f"{sign}{paise // 100}.{paise % 100:02d}"


@dataclass
class Row:
    kind: str                 # text | rule | blank | qr
    text: str = ""
    align: str = "left"
    bold: bool = False
    size: str = "normal"      # normal | tall | big
    cols: tuple = field(default_factory=tuple)  # for "pair": (left, right) laid out across the width


def _wrap(text: str, width: int) -> list[str]:
    out = []
    for part in str(text).split("\n"):
        out += textwrap.wrap(ascii_safe(part), width) or [""]
    return out


def _pair(left: str, right: str, width: int) -> str:
    left, right = ascii_safe(left), ascii_safe(right)
    gap = width - len(left) - len(right)
    return left + " " * max(gap, 1) + right if gap >= 1 else left[: max(width - len(right) - 1, 0)] + " " + right


def gift_sentence(g: dict, money) -> str:
    """What the bill says about a gift: "For a purchase of Rs.1500.00 you won: Steel plate (worth Rs.600.00)"."""
    qty = g.get("qty", 1)
    worth = f" (worth Rs.{money(g['worth_paise'])}{' each' if qty > 1 else ''})" if g.get("worth_paise") else ""
    name = (f"{qty} x " if qty > 1 else "") + str(g["name"])
    if g.get("trigger") == "spend" and g.get("min_bill_paise"):
        return f"For a purchase of Rs.{money(g['min_bill_paise'])} you won: {name}{worth}"
    return f"Free gift: {name}{worth}"


MAX_SLIP_ITEMS = 80


def slip_rows(title: str, items, width: int) -> list[Row]:
    """A plain slip (shift summary and the like) from items sent by the screen: {"left","right"} pairs, {"rule": true}, {"text", "center", "bold"}.
    Everything is checked: a slip is short text, never raw printer commands."""
    if not isinstance(items, list) or not items or len(items) > MAX_SLIP_ITEMS:
        raise ValueError("A slip needs between 1 and 80 lines.")
    centre = lambda t, **kw: [Row("text", line, "center", **kw) for line in _wrap(t, width)]  # noqa: E731
    rows: list[Row] = centre(str(title)[:60], bold=True, size="tall") + [Row("rule")]
    for it in items:
        if not isinstance(it, dict):
            raise ValueError("Each slip line must be an object.")
        if it.get("rule"):
            rows.append(Row("rule"))
        elif "left" in it:
            left, right = str(it.get("left", ""))[:80], str(it.get("right", ""))[:40]
            rows.append(Row("text", _pair(left, right, width), bold=bool(it.get("bold"))))
        elif "text" in it:
            text = str(it["text"])[:200]
            rows += centre(text, bold=bool(it.get("bold"))) if it.get("center") else [Row("text", line, bold=bool(it.get("bold"))) for line in _wrap(text, width)]
        else:
            raise ValueError("Each slip line needs left/right, text or rule.")
    return rows


def receipt_rows(inv: dict, width: int, *, duplicate: bool = False, qr: bool = False) -> list[Row]:
    """The bill as rows. `inv` is a sales invoice dict (with lines). Width is the characters per line."""
    shop = inv.get("shop") or {}
    rows: list[Row] = []
    centre = lambda t, **kw: [Row("text", line, "center", **kw) for line in _wrap(t, width)]  # noqa: E731
    if inv.get("status") == "cancelled":
        rows += centre("*** CANCELLED ***", bold=True)
    if duplicate:
        rows += centre("*** DUPLICATE COPY ***", bold=True)
    rows += centre(shop.get("name") or "Shop", bold=True, size="tall")
    for line in (shop.get("address"), shop.get("place")):
        if line:
            rows += centre(line)
    if shop.get("phone"):
        rows += centre(f"Ph: {shop['phone']}")
    if shop.get("gstin"):
        rows += centre(f"GSTIN: {shop['gstin']}")
    rows.append(Row("rule"))
    when = datetime.fromisoformat(inv["created_at"]).astimezone().strftime("%d-%m-%Y %H:%M") if inv.get("created_at") else ""
    rows.append(Row("text", f"Bill: {inv['number']}", bold=True))
    rows.append(Row("text", _pair(f"Date: {when.split(' ')[0]}", when.split(" ")[-1] if when else "", width)))
    if inv.get("cashier_name"):
        rows.append(Row("text", f"Cashier: {inv['cashier_name']}"[:width]))
    if inv.get("customer_name"):
        rows.append(Row("text", f"Customer: {inv['customer_name']}"[:width]))
    rows.append(Row("rule"))
    for l in inv.get("lines", []):
        for part in _wrap(l["name"], width):
            rows.append(Row("text", part, bold=True))
        qty = f"{l['qty']} {l['unit']} x {money(l['price_paise'])}"
        rows.append(Row("text", _pair("  " + qty, money(l["gross_paise"]), width)))
    rows.append(Row("rule"))
    rows.append(Row("text", _pair("Subtotal", money(inv["subtotal_paise"]), width)))
    for o in inv.get("offers") or []:
        rows.append(Row("text", _pair("Offer " + str(o["name"])[:18], "-" + money(o["amount_paise"]), width)))
    loyalty = inv.get("loyalty") or {}
    typed = inv.get("discount_paise", 0) - inv.get("offer_discount_paise", 0) - loyalty.get("discount_paise", 0)
    if typed:
        rows.append(Row("text", _pair("Coupon " + inv["coupon_code"] if inv.get("coupon_code") else "Discount", "-" + money(typed), width)))
    if loyalty.get("redeemed"):
        rows.append(Row("text", _pair(f"Points used ({loyalty['redeemed']})", "-" + money(loyalty.get("discount_paise", 0)), width)))
    if inv.get("tax_paise"):
        rows.append(Row("text", _pair("GST", money(inv["tax_paise"]), width)))
    rows.append(Row("text", _pair("TOTAL", "Rs." + money(inv["total_paise"]), width), bold=True, size="tall"))  # tall = double height, same width
    if inv.get("pay_method") == "credit":
        if inv.get("paid_paise"):
            rows.append(Row("text", _pair("Paid now", money(inv["paid_paise"]), width)))
        rows.append(Row("text", _pair("ON UDHAAR (DUE)", "Rs." + money(inv.get("credit_paise", 0)), width), bold=True))
    else:
        pay = {"cash": "Cash", "upi": "UPI", "card": "Card", "wallet": "Store credit", "giftcard": "Gift card"}.get(inv.get("pay_method", ""), "")
        rows.append(Row("text", _pair(f"Paid by {pay}", "", width).rstrip()))
    if inv.get("cash_given_paise") is not None:
        rows.append(Row("text", _pair("Cash received", money(inv["cash_given_paise"]), width)))
        rows.append(Row("text", _pair("Change", money(inv["change_paise"]), width)))
    # GST breakup by rate: taxable value and tax
    groups: dict[int, list[int]] = {}
    for l in inv.get("lines", []):
        if l["tax_bp"]:
            g = groups.setdefault(l["tax_bp"], [0, 0])
            g[0] += l["total_paise"] - l["tax_paise"]
            g[1] += l["tax_paise"]
    if groups:
        rows.append(Row("rule"))
        rows.append(Row("text", "GST breakup (rate, taxable, GST)"))
        for bp, (taxable, tax) in sorted(groups.items()):
            rows.append(Row("text", _pair(f"{bp / 100:g}%  {money(taxable)}", money(tax), width)))
    if loyalty.get("earned") or loyalty.get("redeemed"):
        rows.append(Row("rule"))
        rows += centre(f"Points earned {loyalty.get('earned', 0)}  Balance {loyalty.get('balance', 0)}", bold=True)
    for g in inv.get("gifts") or []:
        rows.append(Row("rule"))
        rows += centre(gift_sentence(g, money), bold=True)
    if inv.get("status") == "cancelled":
        rows.append(Row("rule"))
        rows += centre("*** CANCELLED ***", bold=True)
    if shop.get("terms"):
        rows.append(Row("rule"))
        rows += [Row("text", line) for line in _wrap(shop["terms"], width)]
    rows.append(Row("rule"))
    if qr:
        rows.append(Row("qr", inv["number"], "center"))
    if shop.get("footer"):
        rows += centre(shop["footer"], bold=True)
    return rows


def to_text(rows: list[Row], width: int) -> str:
    """The same rows as plain text, for the on-screen preview."""
    out = []
    for r in rows:
        if r.kind == "rule":
            out.append("-" * width)
        elif r.kind == "blank":
            out.append("")
        elif r.kind == "qr":
            out.append(f"[QR {r.text}]".center(width))
        else:
            out.append({"left": r.text.ljust(width), "center": r.text.center(width), "right": r.text.rjust(width)}[r.align].rstrip())
    return "\n".join(out) + "\n"


def qr_bytes(value: str, size: int = 6) -> bytes:
    """Native QR code (GS ( k). Works on most Epson-compatible printers."""
    data = ascii_safe(value).encode("ascii")[:200]
    n = len(data) + 3
    return (GS + b"(k\x04\x001A2\x00" + GS + b"(k\x03\x001C" + bytes([size]) + GS + b"(k\x03\x001E1"
            + GS + b"(k" + bytes([n % 256, n // 256]) + b"1P0" + data + GS + b"(k\x03\x001Q0")


DRAWERS = {"2": DRAWER_PIN2, "5": DRAWER_PIN5, "both": DRAWER_PIN2 + DRAWER_PIN5, "dle": DRAWER_DLE, "all": DRAWER_PIN2 + DRAWER_PIN5 + DRAWER_DLE}


def cut_bytes(mode: str, feed: int) -> bytes:
    """Paper moves on from the print head to the blade first (`feed` blank lines), then the cut. 'feed_cut' feeds by itself."""
    return b"\n" * (0 if mode == "feed_cut" else feed) + CUTS.get(mode, CUTS["full"])


def to_escpos(rows: list[Row], width: int, *, cut: bool = True, drawer: str = "", cut_mode: str = "full", feed: int = 6) -> bytes:
    """The printer's bytes. `drawer` is '', '2', '5', 'both', 'dle' or 'all': which drawer signal(s) to send first."""
    out = bytearray(INIT + CODE_PAGE_PC437)
    out += DRAWERS.get(drawer, b"")
    size = {"normal": SIZE_NORMAL, "tall": SIZE_TALL, "big": SIZE_BIG}
    for r in rows:
        if r.kind == "rule":
            out += ALIGN["left"] + ("-" * width).encode() + b"\n"
        elif r.kind == "blank":
            out += b"\n"
        elif r.kind == "qr":
            out += ALIGN["center"] + qr_bytes(r.text) + b"\n" + ALIGN["left"]
        else:
            out += ALIGN[r.align] + (BOLD_ON if r.bold else b"") + size[r.size]
            out += ascii_safe(r.text).encode("ascii", "replace") + b"\n"
            out += SIZE_NORMAL + (BOLD_OFF if r.bold else b"")
    out += ALIGN["left"] + (cut_bytes(cut_mode, feed) if cut else b"\n\n\n")
    return bytes(out)


def drawer_only(pins: str = "both") -> bytes:
    return INIT + DRAWERS.get(pins, DRAWERS["both"])


def cut_only(mode: str = "full", feed: int = 6) -> bytes:
    """A short line of text, then the cut: to find out which cut command this printer obeys."""
    return INIT + ALIGN["center"] + f"Cut test: {mode}".encode() + b"\n" + ALIGN["left"] + cut_bytes(mode, feed)


def test_rows(width: int, paper: int) -> list[Row]:
    stamp = datetime.now().strftime("%d-%m-%Y %H:%M")
    return [Row("text", "TEST PRINT", "center", bold=True, size="tall"), Row("rule"), Row("text", f"Paper: {paper} mm ({width} characters)"),
            Row("text", stamp), Row("rule"), Row("text", "0123456789" * (width // 10) + "0123456789"[: width % 10]),
            Row("text", "If every line above is complete,", "center"), Row("text", "your printer is ready.", "center")]
