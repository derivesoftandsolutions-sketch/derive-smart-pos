"""Tamper-evident log: every entry carries the hash of the one before it.

Pure Python. Changing, removing or inserting an entry in the middle breaks the chain, and `verify_chain`
says where. Removing the newest entries cannot be seen from inside the log alone: keep the newest hash
somewhere else (a printed day-end report, a backup manifest) if that matters.
"""
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable

GENESIS = "0" * 64
FIELDS = ("seq", "at", "actor_id", "actor_name", "action", "target_type", "target_id", "detail", "ip")
SECRET_WORDS = ("password", "passwd", "pin", "token", "secret", "key", "otp")


def canonical(fields: dict[str, Any]) -> bytes:
    body = {name: fields.get(name) for name in FIELDS}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def entry_hash(prev_hash: str, fields: dict[str, Any]) -> str:
    return hashlib.sha256(prev_hash.encode("ascii") + b"|" + canonical(fields)).hexdigest()


def scrub_detail(detail: Any) -> Any:
    """Never let a secret reach the log, even by mistake: values under secret-looking names are hidden."""
    if isinstance(detail, dict):
        return {
            str(k): ("[hidden]" if any(w in str(k).lower() for w in SECRET_WORDS) else scrub_detail(v))
            for k, v in detail.items()
        }
    if isinstance(detail, (list, tuple)):
        return [scrub_detail(v) for v in detail]
    if detail is None or isinstance(detail, (str, int, float, bool)):
        return detail
    return str(detail)


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    checked: int
    bad_seq: int | None = None
    reason: str = ""
    head_hash: str = GENESIS


def verify_chain(entries: Iterable[dict[str, Any]]) -> VerifyResult:
    """`entries` must be in seq order. Each dict holds the FIELDS plus `prev_hash` and `hash`."""
    prev = GENESIS
    expected_seq = 1
    count = 0
    for e in entries:
        if e["seq"] != expected_seq:
            return VerifyResult(False, count, e["seq"], f"entry {expected_seq} is missing", prev)
        if e["prev_hash"] != prev:
            return VerifyResult(False, count, e["seq"], "does not follow the entry before it", prev)
        if entry_hash(prev, e) != e["hash"]:
            return VerifyResult(False, count, e["seq"], "the entry was changed", prev)
        prev = e["hash"]
        expected_seq += 1
        count += 1
    return VerifyResult(True, count, head_hash=prev)
