"""One small HTTP function so the clients can be tested without a network."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable

# (method, url, headers, json body or None) -> (status, parsed json). status 0 = could not connect.
Transport = Callable[[str, str, dict, "dict | None"], "tuple[int, dict]"]


def urllib_transport(method: str, url: str, headers: dict, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw, status = resp.read(), resp.status
    except urllib.error.HTTPError as exc:
        raw, status = exc.read(), exc.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, {}
    try:
        parsed = json.loads(raw or b"{}")
    except ValueError:
        parsed = {}
    return status, parsed if isinstance(parsed, dict) else {}
