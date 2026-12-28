# Changelog

## 0.2.0
- Udhaar reminders: `GET dues/` (customers who owe and have a phone number, biggest first) and `POST send-reminders/` (WhatsApp and/or Telegram, all or ticked
  customers). A polite text with the amount due; never twice in one day per customer (`Reminder` table, migration 0002); Telegram needs a linked chat.
  Optional template `tpl_reminder` (falls back to the bill template). Host provides `MESSAGING_DUES`.

## 0.1.0
- First version: per-shop encrypted credentials, WhatsApp (Meta Cloud API) and Telegram clients, connect form with check and test message,
  send bill, opt-in offers, Telegram linking by code, Help and paid-setup tickets with safe diagnostics, plan lock, Pause/Disconnect.
- Adapted from the ssc_chat_gateway reference (single global config) to many shops with their own secrets.
