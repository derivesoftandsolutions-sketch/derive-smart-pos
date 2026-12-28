"""GST calculations. Pure Python, no Django, no database: they work on plain dictionaries the host hands over (see README).

Money is paise (whole numbers), quantities milli-units, rates basis points (5% = 500).

A bill line carries what GST needs: `rate_bp`, `taxable_paise` (the line's value before tax, after discounts), `tax_paise`, `hsn`, `unit`, `qty_milli`.
The tax is split by the bill's place of supply: the shop's own state = CGST + SGST (half each), another state = IGST.
Where the tax is split, it is done per bill and rate (never per line), so the pieces always add up to the tax on the bill."""
from collections import defaultdict

STATES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana",
    "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland",
    "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand",
    "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh", "97": "Other Territory",
}
DEFAULT_B2CL_LIMIT_PAISE = 100_000_00      # inter-state sales to unregistered buyers above this value are listed bill by bill (₹1 lakh since Aug 2024)

# the unit codes the GST portal knows (UQC) for the units shops use here; anything else is OTH
UQC = {"kg": "KGS", "g": "GMS", "l": "LTR", "ltr": "LTR", "ml": "MLT", "pcs": "PCS", "pc": "PCS", "nos": "NOS", "no": "NOS", "m": "MTR", "box": "BOX", "pack": "PAC",
       "pkt": "PAC", "dozen": "DOZ", "doz": "DOZ", "set": "SET", "pair": "PRS", "bag": "BAG", "bottle": "BTL", "can": "CAN", "ton": "TON", "qtl": "QTL", "sqm": "SQM"}


def uqc(unit: str) -> str:
    return UQC.get((unit or "").strip().lower(), "OTH")


def pos_label(code: str) -> str:
    """Place of supply the way the portal writes it: 33-Tamil Nadu."""
    return f"{code}-{STATES[code]}" if code in STATES else code


def split_tax(tax_paise: int, intra: bool) -> tuple[int, int, int]:
    """(cgst, sgst, igst). Same state: half and half (an odd paisa goes to SGST); another state: all IGST."""
    if intra:
        cgst = tax_paise // 2
        return cgst, tax_paise - cgst, 0
    return 0, 0, tax_paise


def _group_rates(lines: list[dict]) -> dict[int, dict]:
    """One bill's lines by tax rate: taxable value and tax."""
    out: dict[int, dict] = defaultdict(lambda: {"taxable": 0, "tax": 0})
    for ln in lines:
        g = out[ln["rate_bp"]]
        g["taxable"] += ln["taxable_paise"]
        g["tax"] += ln["tax_paise"]
    return out


def _row(rate_bp: int, taxable: int, tax: int, intra: bool) -> dict:
    cgst, sgst, igst = split_tax(tax, intra)
    return {"rate_bp": rate_bp, "taxable_paise": taxable, "cgst_paise": cgst, "sgst_paise": sgst, "igst_paise": igst, "cess_paise": 0}


def _add(a: dict, b: dict, sign: int = 1) -> dict:
    for k in ("taxable_paise", "cgst_paise", "sgst_paise", "igst_paise", "cess_paise"):
        a[k] = a.get(k, 0) + sign * b[k]
    return a


def table_of(doc: dict, shop_state: str, limit_paise: int = DEFAULT_B2CL_LIMIT_PAISE) -> str:
    """Which GSTR-1 table a bill belongs to: b2b (the buyer has a GSTIN), b2cl (to another state, over the limit) or b2cs (everything else)."""
    if doc.get("gstin"):
        return "b2b"
    if doc.get("pos") and doc["pos"] != shop_state and doc["total_paise"] > limit_paise:
        return "b2cl"
    return "b2cs"


def build(invoices: list[dict], notes: list[dict], shop_state: str, limit_paise: int = DEFAULT_B2CL_LIMIT_PAISE) -> dict:
    """Everything the GST views need, from the bills and credit notes of one period.

    b2b / b2cl: one row per bill and rate. b2cs: by place of supply and rate, with small credit notes taken off.
    cdnr: credit notes to registered buyers; cdnur: credit notes against bills listed in b2cl. hsn: by HSN, unit and rate, net of credit notes."""
    b2b, b2cl, cdnr, cdnur = [], [], [], []
    b2cs: dict[tuple, dict] = {}
    hsn: dict[tuple, dict] = {}
    sales = {"taxable_paise": 0, "cgst_paise": 0, "sgst_paise": 0, "igst_paise": 0, "cess_paise": 0}
    returns = dict(sales)
    by_rate: dict[int, dict] = {}

    def hsn_add(ln: dict, intra: bool, sign: int):
        key = (ln.get("hsn", ""), ln.get("unit", ""), ln["rate_bp"])
        h = hsn.setdefault(key, {"hsn": key[0], "name": ln.get("name", ""), "uqc": uqc(key[1]), "rate_bp": key[2], "qty_milli": 0, "total_paise": 0,
                                 "taxable_paise": 0, "igst_paise": 0, "cgst_paise": 0, "sgst_paise": 0, "cess_paise": 0})
        cgst, sgst, igst = split_tax(ln["tax_paise"], intra)       # per line here: the HSN table is a sum of lines, not of bills
        h["qty_milli"] += sign * ln["qty_milli"]
        h["taxable_paise"] += sign * ln["taxable_paise"]
        h["total_paise"] += sign * (ln["taxable_paise"] + ln["tax_paise"])
        h["cgst_paise"] += sign * cgst
        h["sgst_paise"] += sign * sgst
        h["igst_paise"] += sign * igst

    def rate_add(row: dict, sign: int):
        _add(by_rate.setdefault(row["rate_bp"], {"rate_bp": row["rate_bp"], "taxable_paise": 0, "cgst_paise": 0, "sgst_paise": 0, "igst_paise": 0, "cess_paise": 0}), row, sign)
        _add(sales if sign > 0 else returns, row)

    listed_cl = set()
    for inv in invoices:
        intra = (inv.get("pos") or shop_state) == shop_state
        table = table_of(inv, shop_state, limit_paise)
        if table == "b2cl":
            listed_cl.add(inv["number"])
        for rate, g in sorted(_group_rates(inv["lines"]).items()):
            row = _row(rate, g["taxable"], g["tax"], intra)
            rate_add(row, 1)
            if table == "b2b":
                b2b.append({"gstin": inv["gstin"], "name": inv.get("name", ""), "number": inv["number"], "date": inv["date"], "value_paise": inv["total_paise"], "pos": inv["pos"] or shop_state, **row})
            elif table == "b2cl":
                b2cl.append({"number": inv["number"], "date": inv["date"], "value_paise": inv["total_paise"], "pos": inv["pos"], **row})
            else:
                _add(b2cs.setdefault((inv["pos"] or shop_state, rate), {"pos": inv["pos"] or shop_state, **_row(rate, 0, 0, intra)}), row)
        for ln in inv["lines"]:
            hsn_add(ln, intra, 1)

    for n in notes:
        intra = (n.get("pos") or shop_state) == shop_state
        table = "b2b" if n.get("gstin") else ("b2cl" if n.get("orig_table") == "b2cl" or (n.get("pos") and n["pos"] != shop_state and n.get("orig_total_paise", 0) > limit_paise) else "b2cs")
        for rate, g in sorted(_group_rates(n["lines"]).items()):
            row = _row(rate, g["taxable"], g["tax"], intra)
            rate_add(row, -1)
            if table == "b2b":
                cdnr.append({"gstin": n["gstin"], "name": n.get("name", ""), "number": n["number"], "date": n["date"], "invoice_number": n["invoice_number"], "invoice_date": n["invoice_date"],
                             "value_paise": n["total_paise"], "pos": n["pos"] or shop_state, **row})
            elif table == "b2cl":
                cdnur.append({"number": n["number"], "date": n["date"], "invoice_number": n["invoice_number"], "invoice_date": n["invoice_date"], "value_paise": n["total_paise"], "pos": n["pos"], **row})
            else:                                            # a small credit note comes off the consolidated B2C rows
                _add(b2cs.setdefault((n["pos"] or shop_state, rate), {"pos": n["pos"] or shop_state, **_row(rate, 0, 0, intra)}), row, -1)
        for ln in n["lines"]:
            hsn_add(ln, intra, -1)

    net = {k: sales[k] - returns[k] for k in sales}
    return {
        "b2b": b2b, "b2cl": b2cl, "b2cs": sorted(b2cs.values(), key=lambda r: (r["pos"], r["rate_bp"])), "cdnr": cdnr, "cdnur": cdnur,
        "hsn": sorted(hsn.values(), key=lambda r: (r["hsn"], r["rate_bp"], r["uqc"])),
        "by_rate": [by_rate[k] for k in sorted(by_rate)],
        "sales": sales, "returns": returns, "net": net,
        "counts": {"invoices": len(invoices), "notes": len(notes), "b2b": len({r["number"] for r in b2b}), "b2cl": len(listed_cl)},
    }


def itc(purchases: list[dict], shop_state: str) -> dict:
    """Input tax credit: the GST the shop paid on purchases, that it can claim back.

    A purchase counts when the supplier has a GSTIN (a tax invoice) and GST was recorded on its lines. Same state as the shop: CGST + SGST; another state: IGST.
    Purchases with GST but no supplier GSTIN are listed apart as not claimable. Rows are one per purchase and rate."""
    rows, blocked = [], []
    total = {"taxable_paise": 0, "igst_paise": 0, "cgst_paise": 0, "sgst_paise": 0, "cess_paise": 0}
    blocked_tax = 0
    for p in purchases:
        intra = (p.get("pos") or shop_state) == shop_state
        for rate, g in sorted(_group_rates(p["lines"]).items()):
            if g["tax"] <= 0:
                continue
            row = _row(rate, g["taxable"], g["tax"], intra)
            if p.get("gstin"):
                rows.append({"gstin": p["gstin"], "name": p.get("name", ""), "number": p["number"], "bill_no": p.get("bill_no", ""), "date": p["date"], "pos": p.get("pos") or shop_state,
                             "value_paise": p["total_paise"], **row})
                _add(total, row)
            else:
                blocked_tax += g["tax"]
                if p["number"] not in blocked:
                    blocked.append(p["number"])
    return {"rows": rows, "total": total, "tax_paise": total["igst_paise"] + total["cgst_paise"] + total["sgst_paise"], "blocked_tax_paise": blocked_tax, "blocked": blocked}


def three_b(rep: dict, shop_state: str) -> dict:
    """GSTR-3B Table 3.1 and 3.2, net of credit notes.
    3.1(a) taxable outward supplies (rate above 0); 3.1(c) nil-rated or exempt (rate 0).
    3.2 inter-state supplies to unregistered buyers, by place of supply (B2B buyers with a GSTIN are not in 3.2)."""
    taxable = {"taxable_paise": 0, "igst_paise": 0, "cgst_paise": 0, "sgst_paise": 0, "cess_paise": 0}
    nil = {"taxable_paise": 0}
    for r in rep["by_rate"]:
        if r["rate_bp"] > 0:
            _add(taxable, r)
        else:
            nil["taxable_paise"] += r["taxable_paise"]
    inter: dict[str, dict] = {}
    rows = rep["b2cl"] + rep["b2cs"]
    for r in rows:
        if r["pos"] and r["pos"] != shop_state and r["rate_bp"] > 0:
            g = inter.setdefault(r["pos"], {"pos": r["pos"], "taxable_paise": 0, "igst_paise": 0})
            g["taxable_paise"] += r["taxable_paise"]
            g["igst_paise"] += r["igst_paise"]
    for r in rep["cdnur"]:
        if r["pos"] and r["pos"] != shop_state and r["rate_bp"] > 0:
            g = inter.setdefault(r["pos"], {"pos": r["pos"], "taxable_paise": 0, "igst_paise": 0})
            g["taxable_paise"] -= r["taxable_paise"]
            g["igst_paise"] -= r["igst_paise"]
    tax = taxable["igst_paise"] + taxable["cgst_paise"] + taxable["sgst_paise"]
    claim = rep.get("itc", {}).get("total", {"igst_paise": 0, "cgst_paise": 0, "sgst_paise": 0})
    return {"outward_taxable": taxable, "nil_exempt": nil, "inter_state_unregistered": sorted(inter.values(), key=lambda r: r["pos"]), "tax_payable_paise": tax,
            "itc": {k: claim[k] for k in ("igst_paise", "cgst_paise", "sgst_paise")}, "itc_paise": rep.get("itc", {}).get("tax_paise", 0),
            "net_payable_paise": tax - rep.get("itc", {}).get("tax_paise", 0)}


def checks(invoices: list[dict], shop: dict) -> list[dict]:
    """Things to fix before filing. Each: {code, message, count}."""
    out = []
    if not shop.get("gstin"):
        out.append({"code": "NO_SHOP_GSTIN", "message": "Add your shop's GSTIN in Store Settings. Bills made without it cannot be filed.", "count": 0})
    if not shop.get("state_code"):
        out.append({"code": "NO_SHOP_STATE", "message": "Choose your shop's state in Store Settings: it decides CGST/SGST or IGST.", "count": 0})
    bad = sorted({inv["number"] for inv in invoices for ln in inv["lines"] if ln["rate_bp"] > 0 and not (ln.get("hsn") or "").strip()})
    if bad:
        out.append({"code": "NO_HSN", "message": "Some taxed items have no HSN code. Add it on the product (the first bills: " + ", ".join(bad[:5]) + ").", "count": len(bad)})
    return out
