"""Reads the host's MEETINGS_* settings. The module imports nothing from the host.

MEETINGS_AUDIT_SINK     optional, like the other modules
MEETINGS_FEATURE_CHECK  optional, plan feature `meetings`
MEETINGS_PEOPLE         "module.path" with people(): who can be invited  -> [{"id", "name", "email"}]
MEETINGS_NOTIFY         "module.path" with notify(actor, user_id, text): puts the invitation in that person's message window
MEETINGS_STUN           list of stun: urls
MEETINGS_TURN           optional {"urls": [...], "username": "", "credential": ""}: a relay for people on strict networks
MEETINGS_SECRET         the key the join codes are signed with (the host passes its secret key)"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("dsp_meetings")


def get(name: str, default=None):
    return getattr(settings, f"MEETINGS_{name}", default)


def secret() -> str:
    return str(get("SECRET", "") or settings.SECRET_KEY)


def audit(action: str, *, actor=None, target_type: str = "", target_id="", detail=None, ip: str = "") -> None:
    path = get("AUDIT_SINK", "")
    if not path:
        return
    try:
        import_string(path)(
            action, actor_id=str(actor.id) if actor else "", actor_name=getattr(actor, "email", "") if actor else "",
            target_type=target_type, target_id=str(target_id or ""), detail=detail or {}, ip=ip,
        )
    except Exception:
        log.exception("could not write audit entry %s", action)


def feature_allowed() -> bool:
    path = get("FEATURE_CHECK", "")
    if not path:
        return True
    try:
        return bool(import_string(path)("meetings"))
    except Exception:
        log.exception("feature check failed")
        return True


def people() -> list[dict]:
    path = get("PEOPLE", "")
    return list(import_string(path + ".people")()) if path else []


def notify(actor, user_id, text: str) -> bool:
    path = get("NOTIFY", "")
    if not path:
        return False
    try:
        import_string(path + ".notify")(actor, user_id, text)
        return True
    except Exception:
        log.exception("could not send the invitation message")
        return False


def ice_servers() -> list[dict]:
    out = [{"urls": list(get("STUN", ["stun:stun.l.google.com:19302"]))}]
    turn = get("TURN")
    if turn and turn.get("urls"):
        out.append({"urls": list(turn["urls"]), "username": turn.get("username", ""), "credential": turn.get("credential", "")})
    return out
