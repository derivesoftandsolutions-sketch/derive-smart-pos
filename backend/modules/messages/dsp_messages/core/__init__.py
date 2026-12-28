"""Rules for chat messages. Pure Python."""
MAX_BODY = 1000
PREVIEW = 60


def clean_body(raw) -> str:
    """Trim, drop control characters except new lines, and keep at most MAX_BODY characters."""
    text = "".join(ch for ch in str(raw or "") if ch in "\n" or ch >= " ").strip()
    return text[:MAX_BODY]


def preview(body: str, has_image: bool) -> str:
    line = " ".join((body or "").split())
    if not line:
        return "Picture" if has_image else ""
    text = line[:PREVIEW] + ("…" if len(line) > PREVIEW else "")
    return ("Picture · " + text) if has_image else text
