"""The shop's scale settings: how the scale is connected, how the shop wants to weigh, and the loose items pinned on the billing screen."""
import json

from ..core import (BAUDS, CONNECTIONS, FLOWS, MODES, PARITIES, PROFILES, UNITS, RuleError, clean_choice, clean_int, clean_pattern, clean_pins,
                    clean_text)
from . import conf
from .models import Setting

DEFAULTS = {
    "enabled": "0", "mode": "both", "connection": "serial", "profile": "auto", "baud": "9600", "data_bits": "8", "parity": "none", "stop_bits": "1", "flow": "none",
    "unit": "auto", "poll_command": "", "poll_ms": "300", "stable_ms": "600", "noise_g": "5", "min_g": "5", "pattern": "", "pins": "[]",
}


class ScalesError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except RuleError as exc:
        raise ScalesError(exc.code, exc.message) from None


def get_settings() -> dict:
    m = {**DEFAULTS, **dict(Setting.objects.filter(key__in=DEFAULTS).values_list("key", "value"))}
    try:
        pins = json.loads(m["pins"])
    except ValueError:
        pins = []
    allowed = conf.feature_allowed()
    return {
        "allowed": allowed, "enabled": m["enabled"] == "1" and allowed, "mode": m["mode"], "connection": m["connection"], "profile": m["profile"],
        "baud": int(m["baud"]), "data_bits": int(m["data_bits"]), "parity": m["parity"], "stop_bits": int(m["stop_bits"]), "flow": m["flow"], "unit": m["unit"],
        "poll_command": m["poll_command"], "poll_ms": int(m["poll_ms"]), "stable_ms": int(m["stable_ms"]), "noise_g": int(m["noise_g"]), "min_g": int(m["min_g"]),
        "pattern": m["pattern"], "pins": pins if isinstance(pins, list) else [],
        "helper_ready": Setting.objects.filter(key="helper_hash").exists(),
    }


def update_settings(actor, data: dict, ip: str = "") -> dict:
    if not conf.feature_allowed():
        raise ScalesError("FEATURE_LOCKED", "Weighing scales are not included in your plan.", 403)
    before = get_settings()
    put: dict[str, str] = {}
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise ScalesError("BAD_VALUE", "Switch it on or off: true or false.")
        put["enabled"] = "1" if data["enabled"] else "0"
    for key, allowed, label in (("mode", MODES, "Weighing mode"), ("connection", CONNECTIONS, "Connection"), ("profile", PROFILES, "Scale type"),
                                ("unit", UNITS, "Unit"), ("parity", PARITIES, "Parity"), ("flow", FLOWS, "Flow control")):
        if key in data:
            put[key] = str(_wrap(clean_choice, data[key], allowed, label))
    if "baud" in data:
        put["baud"] = str(_wrap(clean_choice, data["baud"], BAUDS, "Baud rate"))
    if "data_bits" in data:
        put["data_bits"] = str(_wrap(clean_choice, data["data_bits"], (7, 8), "Data bits"))
    if "stop_bits" in data:
        put["stop_bits"] = str(_wrap(clean_choice, data["stop_bits"], (1, 2), "Stop bits"))
    if "poll_command" in data:
        put["poll_command"] = _wrap(clean_text, data["poll_command"], "Request command", 20)
    if "poll_ms" in data:
        put["poll_ms"] = str(_wrap(clean_int, data["poll_ms"], "Ask the scale every (ms)", 100, 5000))
    if "stable_ms" in data:
        put["stable_ms"] = str(_wrap(clean_int, data["stable_ms"], "Steady for (ms)", 100, 5000))
    if "noise_g" in data:
        put["noise_g"] = str(_wrap(clean_int, data["noise_g"], "Ignore changes under (g)", 0, 500))
    if "min_g" in data:
        put["min_g"] = str(_wrap(clean_int, data["min_g"], "Smallest weight to bill (g)", 1, 1000))
    if "pattern" in data:
        put["pattern"] = _wrap(clean_pattern, data["pattern"])
    if "pins" in data:
        put["pins"] = json.dumps(_wrap(clean_pins, data["pins"]))
    if (put.get("profile") or before["profile"]) == "custom" and not (put.get("pattern", before["pattern"])):
        raise ScalesError("NEED_PATTERN", "A custom scale type needs a line pattern.")
    for k, v in put.items():
        Setting.objects.update_or_create(key=k, defaults={"value": v})
    after = get_settings()
    if after != before:
        conf.audit("scales.settings_changed", actor=actor, target_type="scales_settings", target_id="scales",
                   detail={k: [before[k], after[k]] for k in after if before[k] != after[k] and k != "pins"}, ip=ip)
    return after
