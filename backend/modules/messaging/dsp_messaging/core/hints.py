"""Plain advice for the errors shop owners meet most. Looked up by the provider's own error number (the Help screen shows it)."""
from __future__ import annotations

HINTS = {
    "190": "The access token has expired or was cancelled. Make a permanent token (Meta Business Settings → System users → Generate token) and save it again.",
    "102": "The access token has expired. Make a permanent token and save it again.",
    "200": "The token does not have permission for WhatsApp. When you make it, tick whatsapp_business_messaging and whatsapp_business_management.",
    "10": "The token does not have permission for this phone number. Add the WhatsApp account to the system user in Meta Business Settings.",
    "100": "A number or ID is wrong. Check the Phone number ID and the WhatsApp Business Account ID on the API Setup screen.",
    "131030": "That number is not allowed yet. With Meta's free test number, add the receiver under API Setup → To, and confirm the code WhatsApp sends.",
    "131047": "The 24-hour window is closed. Use an approved template (set its name in the form) for people who have not written to you today.",
    "131026": "WhatsApp could not deliver to that number. Check the number, and that the person uses WhatsApp.",
    "131056": "Too many messages to the same person too fast. Wait a minute and try again.",
    "132001": "The template name or language does not exist. Copy the exact name and language code from WhatsApp Manager → Message templates.",
    "132000": "The template needs a different number of values. Use a template with one variable in the body ({{1}}).",
    "132012": "The template text does not match its approved form. Use a template with one body variable ({{1}}).",
    "133010": "The phone number is not registered for the Cloud API. Finish adding it in WhatsApp → API Setup.",
    "80007": "Meta's message limit was reached. Wait and try again.",
    "130429": "Too many messages at once. Wait a minute and try again.",
    "401": "Telegram does not accept this token. Make a new one in BotFather (/token) and save it again.",
    "400": "Telegram could not send. The person has to open your bot and press Start first.",
    "403": "The person blocked the bot or never started it. They need to open your bot and press Start.",
    "404": "Telegram does not know this bot. Check the token.",
}
NETWORK = "The computer could not reach the internet. Check the connection and try again."


def advice(code: str, ref: str) -> str:
    if code == "NETWORK":
        return NETWORK
    return HINTS.get(str(ref), "")
