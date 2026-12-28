"""Checks the shop's typed values BEFORE anything is saved or sent. Returns (clean values, {field: message})."""
from __future__ import annotations

import re

from .whatsapp import normalize_number

TOKEN_RE = re.compile(r"^\d{6,12}:[A-Za-z0-9_-]{30,50}$")


def _digits(value: str, label: str, errors: dict, field: str, lo: int = 5, hi: int = 25) -> str:
    v = re.sub(r"\s", "", str(value or ""))
    if not v.isdigit() or not lo <= len(v) <= hi:
        errors[field] = f"{label} is a number (digits only)."
    return v


def validate_whatsapp(raw: dict, default_country: str = "91") -> tuple[dict, dict]:
    errors: dict = {}
    token = re.sub(r"\s", "", str(raw.get("token") or ""))
    if len(token) < 30 or not re.fullmatch(r"[A-Za-z0-9_|-]+", token):
        errors["token"] = "Paste the access token exactly as Meta shows it."
    clean = {
        "token": token,
        "phone_id": _digits(raw.get("phone_id"), "Phone number ID", errors, "phone_id"),
        "waba_id": _digits(raw.get("waba_id"), "WhatsApp Business Account ID", errors, "waba_id"),
        "owner_to": normalize_number(raw.get("owner_to") or "", default_country),
        "tpl_invoice": str(raw.get("tpl_invoice") or "").strip()[:80],
        "tpl_offer": str(raw.get("tpl_offer") or "").strip()[:80],
        "tpl_reminder": str(raw.get("tpl_reminder") or "").strip()[:80],
        "tpl_lang": str(raw.get("tpl_lang") or "en").strip()[:10] or "en",
    }
    if not 11 <= len(clean["owner_to"]) <= 15:
        errors["owner_to"] = "Your own WhatsApp number, with country code (for example 919800000000)."
    for f in ("tpl_invoice", "tpl_offer", "tpl_reminder"):
        if clean[f] and not re.fullmatch(r"[a-z0-9_]+", clean[f]):
            errors[f] = "Template names use small letters, digits and underscores only."
    return clean, errors


def validate_telegram(raw: dict) -> tuple[dict, dict]:
    errors: dict = {}
    token = re.sub(r"\s", "", str(raw.get("token") or ""))
    if not TOKEN_RE.match(token):
        errors["token"] = "The token from BotFather looks like 123456789:AAH... Paste all of it."
    return {"token": token}, errors
