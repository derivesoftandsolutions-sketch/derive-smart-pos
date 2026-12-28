"""A pretend internet for the tests: records every call and answers like Meta / Telegram unless told otherwise."""
calls: list = []
fail: dict = {}        # substring of the url -> (status, body)
updates: list = []     # what getUpdates returns


def reset():
    plan_on[0] = True
    INVOICES.clear()
    DUES.clear()
    calls.clear()
    fail.clear()
    updates.clear()


def transport(method, url, headers, body=None):
    calls.append((method, url, headers, body))
    if "EXPIRED" in (headers.get("Authorization", "") + url):          # a token the pretend Meta no longer accepts
        return 401, {"error": {"code": 190, "message": "Error validating access token: Session has expired"}}
    for part, answer in fail.items():
        if part in url or (body and part in str(body)):
            return answer
    if "api.telegram.org" in url:
        if url.endswith("/getMe"):
            return 200, {"ok": True, "result": {"id": 1, "username": "myshop_bot", "first_name": "Shop"}}
        if url.endswith("/getUpdates"):
            return 200, {"ok": True, "result": list(updates)}
        return 200, {"ok": True, "result": {}}
    if method == "GET" and "message_templates" in url:
        return 200, {"data": [{"name": "shop_invoice", "language": "en", "status": "APPROVED"}]}
    if method == "GET":
        return 200, {"display_phone_number": "+91 98000 00000", "verified_name": "Root and Seed"}
    return 200, {"messages": [{"id": "wamid.1"}]}


def sent():
    """Bodies of every POST to a messages / sendMessage endpoint."""
    return [b for m, u, h, b in calls if m == "POST" and (u.endswith("/messages") or u.endswith("/sendMessage"))]


# ---- host providers for the tests ----
plan_on = [True]
INVOICES: dict = {}
DUES: list = []


def feature(key):
    return plan_on[0]


def invoice(invoice_id):
    return INVOICES.get(str(invoice_id))


def customers(q):
    return [{"name": "Asha", "phone": "9800000001"}, {"name": "Ben", "phone": "9800000002"}]


def shop():
    return {"name": "Root & Seed"}


def dues():
    return list(DUES)
