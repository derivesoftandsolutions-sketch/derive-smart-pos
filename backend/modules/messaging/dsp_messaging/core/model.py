from __future__ import annotations

WHATSAPP = "whatsapp"
TELEGRAM = "telegram"
CHANNELS = (WHATSAPP, TELEGRAM)


class ChatError(Exception):
    """A send or check that failed. `code` is ours (NETWORK, WHATSAPP_REFUSED, TELEGRAM_REFUSED); `ref` is the provider's own
    error number when there is one (Meta's 190, 131047 ...), which the Help screen turns into plain advice."""

    def __init__(self, code: str, message: str, ref: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.ref = ref
