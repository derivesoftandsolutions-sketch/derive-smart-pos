from __future__ import annotations

from .http import Transport, urllib_transport
from .model import ChatError

API = "https://api.telegram.org"
MAX_TEXT = 4000  # Telegram allows 4096


class TelegramClient:
    def __init__(self, token: str, transport: Transport = urllib_transport) -> None:
        self._token = token
        self._transport = transport

    def _call(self, method: str, body: dict) -> dict:
        status, data = self._transport("POST", f"{API}/bot{self._token}/{method}", {}, body)
        if status == 0:
            raise ChatError("NETWORK", "Could not reach Telegram.")
        if status != 200 or not data.get("ok"):
            raise ChatError("TELEGRAM_REFUSED", str(data.get("description") or f"Telegram refused the request ({status}).")[:160], str(data.get("error_code") or status))
        return data

    def me(self) -> dict:
        """Proves the token. Returns the bot: {id, username, first_name}."""
        result = self._call("getMe", {}).get("result")
        return result if isinstance(result, dict) else {}

    def send(self, chat_id: str, text: str) -> None:
        self._call("sendMessage", {"chat_id": chat_id, "text": text[:MAX_TEXT]})

    def forget_webhook(self) -> None:
        """getUpdates (how people are linked) does not work while a webhook is set."""
        self._call("deleteWebhook", {})

    def updates(self, offset: int = 0) -> list[dict]:
        result = self._call("getUpdates", {"offset": offset, "timeout": 0, "allowed_updates": ["message"]}).get("result")
        return [u for u in result if isinstance(u, dict)] if isinstance(result, list) else []


def private_texts(updates: list[dict]) -> list[tuple[int, str, str, str]]:
    """(update_id, chat_id, text, first_name) for every text a person sent to the bot in a private chat."""
    out = []
    for u in updates:
        m = u.get("message")
        if not isinstance(m, dict) or not isinstance(m.get("text"), str):
            continue
        chat = m.get("chat")
        if not isinstance(chat, dict) or chat.get("type") != "private" or "id" not in chat:
            continue
        sender = m.get("from") if isinstance(m.get("from"), dict) else {}
        out.append((int(u.get("update_id", 0)), str(chat["id"]), m["text"].strip(), str(sender.get("first_name", ""))[:60]))
    return out
