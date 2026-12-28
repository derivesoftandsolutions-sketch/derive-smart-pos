"""dsp_messaging core: clients, checks and wording. Pure Python (no Django)."""
from .hints import advice
from .http import Transport, urllib_transport
from .model import CHANNELS, TELEGRAM, WHATSAPP, ChatError
from .telegram import TelegramClient, private_texts
from .text import clean_text, invoice_text, mask_number, reminder_text, rupees
from .validate import validate_telegram, validate_whatsapp
from .whatsapp import WhatsAppClient, flat, normalize_number

__all__ = ["advice", "Transport", "urllib_transport", "CHANNELS", "TELEGRAM", "WHATSAPP", "ChatError", "TelegramClient", "private_texts",
           "clean_text", "invoice_text", "mask_number", "reminder_text", "rupees", "validate_telegram", "validate_whatsapp", "WhatsAppClient", "flat", "normalize_number"]
