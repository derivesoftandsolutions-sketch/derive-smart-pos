# dsp_messaging API (mounted at `/api/messaging/`)

Errors: `{ "ok": false, "code", "message", "fields": {box: message} }`. `FEATURE_LOCKED` (403) when the plan lacks messaging.

| Route | Who | What |
|---|---|---|
| `GET summary/` | billing staff | `{enabled, whatsapp: bool, telegram: bool}`: which channels can send now |
| `POST send-invoice/` | billing staff | `{invoice_id, channel, to?}`. WhatsApp: `to` or the bill's number. Telegram: customer must be linked |
| `GET /` | admin | both channels (state, problem, advice, non-secret config, `token_hint` = last 4, `owner_code` while Telegram waits), support contact |
| `PUT channels/<whatsapp\|telegram>/` | admin | save + check + test message. WhatsApp: `token, phone_id, waba_id, owner_to, tpl_invoice?, tpl_offer?, tpl_lang?`. Telegram: `token`. Blank `token` keeps the saved one |
| `POST channels/<c>/check/` | admin | check again |
| `POST channels/<c>/pause/` | admin | `{paused: bool}` |
| `DELETE channels/<c>/` | admin | delete the saved credentials |
| `POST telegram/poll/` | admin | read new messages sent to the bot (links owner and customers, handles STOP) |
| `POST telegram/link-code/` | admin | `{phone, name}` -> `{code, bot}` for a customer to send to the bot |
| `GET contacts/?q=` / `POST contacts/` | admin | customers merged with consent; `{phone, name?, whatsapp?: bool, telegram?: false}` |
| `POST send-offer/` | admin | `{text, channels: [...]}` -> `{sent, failed, skipped, by_channel}` to opted-in customers only (max 200 per channel) |
| `GET log/` | admin | recent sends: no text, masked number, plain advice on failures |
| `GET/POST tickets/` | admin | list (with diagnostics + contact options) / create `{kind: help\|setup, channel?, contact_name, contact_phone, contact_email?, notes?, include_diagnostics?}` |
| `GET dues/` | admin | `{dues: [{phone, name, due_paise, telegram, reminded_at}]}` customers who owe money and can be reached |
| `POST send-reminders/` | admin | `{channels: [...], phones?: [...]}` (no `phones` = everyone who owes) -> `{sent, failed, skipped_recent, skipped_unreachable, by_channel}` |
