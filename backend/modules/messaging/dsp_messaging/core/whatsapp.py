from __future__ import annotations

import re

from .http import Transport, urllib_transport
from .model import ChatError

GRAPH = "https://graph.facebook.com"
MAX_TEXT = 4000      # WhatsApp allows 4096
MAX_VARIABLE = 900   # one template variable


def normalize_number(raw: str, default_country: str = "91") -> str:
    """Digits only, with the country code, as WhatsApp wants it. A 10-digit number gets the shop's country code (91 = India)."""
    digits = re.sub(r"\D", "", str(raw))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 10 and default_country:
        digits = default_country + digits
    return digits


def flat(text: str) -> str:
    """A template variable cannot hold line breaks, tabs or long runs of spaces."""
    return " | ".join(part.strip() for part in str(text).splitlines() if part.strip())[:MAX_VARIABLE]


class WhatsAppClient:
    def __init__(self, token: str, phone_id: str, *, version: str = "v21.0", transport: Transport = urllib_transport) -> None:
        self._token = token
        self._phone_id = phone_id
        self._version = version
        self._transport = transport

    def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        status, data = self._transport(method, f"{GRAPH}/{self._version}/{path}", {"Authorization": f"Bearer {self._token}"}, body)
        if status == 0:
            raise ChatError("NETWORK", "Could not reach WhatsApp.")
        if status >= 300:
            error = data.get("error") if isinstance(data.get("error"), dict) else {}
            raise ChatError("WHATSAPP_REFUSED", str(error.get("message") or f"WhatsApp refused the request ({status}).")[:160],
                            str(error.get("code") or status))
        return data

    # ---- checks ----
    def phone_info(self) -> dict:
        """Proves the token and the phone number id belong together. Returns {display_phone_number, verified_name, quality_rating}."""
        return self._call("GET", f"{self._phone_id}?fields=display_phone_number,verified_name,quality_rating")

    def templates(self, waba_id: str) -> list[dict]:
        """The shop's message templates: [{name, language, status, category}]."""
        data = self._call("GET", f"{waba_id}/message_templates?limit=100&fields=name,language,status,category")
        rows = data.get("data")
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []

    # ---- sending ----
    def _send(self, body: dict) -> None:
        self._call("POST", f"{self._phone_id}/messages", {"messaging_product": "whatsapp", **body})

    def send_text(self, to: str, text: str) -> None:
        """Free text. WhatsApp only allows it within 24 hours of the person's last message to you."""
        self._send({"to": to, "type": "text", "text": {"body": text[:MAX_TEXT]}})

    def send_template(self, to: str, name: str, language: str, variables: list[str] | None = None) -> None:
        template = {"name": name, "language": {"code": language}}
        if variables:
            template["components"] = [{"type": "body", "parameters": [{"type": "text", "text": flat(v) or "-"} for v in variables]}]
        self._send({"to": to, "type": "template", "template": template})
