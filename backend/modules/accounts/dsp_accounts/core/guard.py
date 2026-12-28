"""Deny by default: decide what a request needs. Pure Python.

A rule is (path_prefix, methods, permission). The FIRST matching rule wins, so put specific rules first.
`methods` is "*" or a string/list such as "POST" or ["GET", "HEAD"]. A path with no rule is refused.
"""
from dataclasses import dataclass

from .permissions import AUTHENTICATED, PUBLIC

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass(frozen=True)
class Decision:
    kind: str  # "public" | "login" | "permission" | "no_rule" | "bad_path"
    permission: str = ""


def is_clean(path: str) -> bool:
    """No ".." or "." segments, no doubled slashes, no backslash or NUL. Such a path is never a real route."""
    if not path.startswith("/") or "\\" in path or "\x00" in path:
        return False
    segments = path[1:].split("/")
    if segments and segments[-1] == "":
        segments = segments[:-1]  # one trailing slash is normal
    return all(seg not in ("", ".", "..") for seg in segments)


def _normalize(path: str) -> str:
    return "/" + path.strip("/")


def _matches(prefix: str, path: str) -> bool:
    prefix = _normalize(prefix)
    return path == prefix or path.startswith(prefix + "/")


def _method_ok(methods, method: str) -> bool:
    if methods in ("*", None):
        return True
    if isinstance(methods, str):
        return method.upper() == methods.upper()
    return method.upper() in {m.upper() for m in methods}


def decide(path: str, method: str, rules) -> Decision:
    if path != "/" and not is_clean(path):
        return Decision("bad_path")
    path = _normalize(path)
    for prefix, methods, permission in rules:
        if _matches(prefix, path) and _method_ok(methods, method):
            if permission == PUBLIC:
                return Decision("public")
            if permission == AUTHENTICATED:
                return Decision("login")
            return Decision("permission", permission)
    return Decision("no_rule")
