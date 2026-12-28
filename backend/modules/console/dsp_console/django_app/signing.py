"""The licence signature: Ed25519. The private key stays on this server; the public key goes into every shop's settings."""
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dsp_console.core import b64, canonical

from . import conf


def _private() -> Ed25519PrivateKey:
    path = conf.key_file()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        key = Ed25519PrivateKey.generate()
        path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return key
    return serialization.load_pem_private_key(path.read_bytes(), password=None)


def public_key() -> str:
    """The key to give the shops (base64 of the 32 raw bytes)."""
    return b64(_private().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))


def sign(payload: dict) -> str:
    return b64(_private().sign(canonical(payload)))
