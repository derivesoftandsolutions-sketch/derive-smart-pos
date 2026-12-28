"""Encrypts the shop's tokens before they touch the database. The key comes from the host's secret key (or MESSAGING_VAULT_KEY),
so a copy of the database alone shows nothing. If the key changes, the saved tokens cannot be read and the shop enters them again."""
import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from . import conf


def _fernet() -> Fernet:
    seed = str(conf.get("VAULT_KEY", "") or conf.secret_key())
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"dsp-messaging-vault|" + seed.encode()).digest()))


def seal(values: dict) -> str:
    return _fernet().encrypt(json.dumps(values).encode()).decode()


def unseal(blob: str) -> dict:
    if not blob:
        return {}
    try:
        data = json.loads(_fernet().decrypt(blob.encode()))
    except (InvalidToken, ValueError):
        return {}
    return data if isinstance(data, dict) else {}
