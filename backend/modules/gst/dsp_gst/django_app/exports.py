"""CSV files shaped like the tables of the GSTR-1 offline tool, so a CA can paste them in. Amounts are in rupees with two decimals."""
import csv
import io

from ..core import pos_label, uqc  # noqa: F401


def rupees(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    paise = abs(paise)
    return f"{sign}{paise // 100}.{paise % 100:02d}"


def rate(bp: int) -> str:
    return f"{bp / 100:g}"


def qty(milli: int) -> str:
    return f"{milli / 1000:.3f}".rstrip("0").rstrip(".") if milli % 1000 else str(milli // 1000)


def _csv(header: list[str], rows: list[list]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue()


def _safe(text) -> str:
    """A cell that starts with = + - @ can run as a formula in a spreadsheet."""
    s = str(text)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def _tax(r) -> list:
    return [rupees(r["igst_paise"]), rupees(r["cgst_paise"]), rupees(r["sgst_paise"]), rupees(r["cess_paise"])]


TABLES = ("b2b", "b2cl", "b2cs", "cdnr", "cdnur", "hsn", "summary", "itc")


def table_csv(name: str, rep: dict) -> str:
    if name == "b2b":
        return _csv(["GSTIN/UIN of Recipient", "Receiver Name", "Invoice Number", "Invoice date", "Invoice Value", "Place Of Supply", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [[r["gstin"], _safe(r["name"]), r["number"], r["date"], rupees(r["value_paise"]), pos_label(r["pos"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["b2b"]])
    if name == "b2cl":
        return _csv(["Invoice Number", "Invoice date", "Invoice Value", "Place Of Supply", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [[r["number"], r["date"], rupees(r["value_paise"]), pos_label(r["pos"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["b2cl"]])
    if name == "b2cs":
        return _csv(["Type", "Place Of Supply", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [["OE", pos_label(r["pos"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["b2cs"]])
    if name == "cdnr":
        return _csv(["GSTIN/UIN of Recipient", "Receiver Name", "Note Number", "Note Date", "Note Type", "Original Invoice Number", "Original Invoice Date", "Note Value", "Place Of Supply", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [[r["gstin"], _safe(r["name"]), r["number"], r["date"], "C", r["invoice_number"], r["invoice_date"], rupees(r["value_paise"]), pos_label(r["pos"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["cdnr"]])
    if name == "cdnur":
        return _csv(["UR Type", "Note Number", "Note Date", "Note Type", "Original Invoice Number", "Original Invoice Date", "Note Value", "Place Of Supply", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [["B2CL", r["number"], r["date"], "C", r["invoice_number"], r["invoice_date"], rupees(r["value_paise"]), pos_label(r["pos"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["cdnur"]])
    if name == "hsn":
        return _csv(["HSN", "Description", "UQC", "Total Quantity", "Total Value", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [[r["hsn"], _safe(r["name"]), r["uqc"], qty(r["qty_milli"]), rupees(r["total_paise"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["hsn"]])
    if name == "itc":
        return _csv(["GSTIN of Supplier", "Supplier Name", "Our Purchase No", "Supplier Bill No", "Bill date", "Bill Value", "Place Of Supply", "Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [[r["gstin"], _safe(r["name"]), r["number"], _safe(r["bill_no"]), r["date"], rupees(r["value_paise"]), pos_label(r["pos"]), rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["itc"]["rows"]])
    if name == "summary":
        return _csv(["Rate", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    [[rate(r["rate_bp"]), rupees(r["taxable_paise"]), *_tax(r)] for r in rep["by_rate"]])
    raise KeyError(name)
