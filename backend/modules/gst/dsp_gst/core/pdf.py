"""A very small PDF writer: plain text on A4 pages in Courier. No libraries, so nothing extra to install. Text only (Latin letters, digits, punctuation)."""

_W, _H, _MARGIN, _SIZE, _LEAD = 595, 842, 40, 9, 11.5
PER_PAGE = int((_H - 2 * _MARGIN) // _LEAD)
WIDTH = 92                                         # characters that fit a line at this size


def _esc(line: str) -> bytes:
    b = line.replace("₹", "Rs.").encode("latin-1", "replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def text_pdf(lines: list[str], title: str = "") -> bytes:
    pages = [lines[i:i + PER_PAGE] for i in range(0, max(len(lines), 1), PER_PAGE)] or [[]]
    objs: list[bytes] = []                          # object n is objs[n-1]
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    font_id = 3 + 2 * len(pages)
    for i, page in enumerate(pages):
        body = [f"BT /F1 {_SIZE} Tf {_LEAD} TL {_MARGIN} {_H - _MARGIN - _SIZE} Td".encode()]
        for ln in page:
            body.append(b"(" + _esc(ln[:WIDTH + 20]) + b") Tj T*")
        body.append(b"ET")
        stream = b"\n".join(body)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_W} {_H}] /Contents {4 + 2 * i} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode())
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
    info_id = len(objs) + 1
    objs.append(b"<< /Title (" + _esc(title) + b") /Producer (derive-pos) >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info {info_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)
