# dsp_messaging: WhatsApp and Telegram for the shop's own customers

Plug-and-play module. A shop connects **its own** WhatsApp Business (Meta Cloud API) account and **its own** Telegram bot, then sends
bills, offers and discounts to its customers. derive-pos only sends through the shop's credentials: Meta's message charges go to the
shop's own Meta account, never through us. (The super-admin broadcast tool is a separate project; this module is per shop.)

## What it does
- **Connect form** per channel. Values are checked (format, then Meta/Telegram), a **test message** goes to the owner, and only then
  does the channel become *Connected*. States: Not set up, Connected, Needs attention (with plain advice), Paused.
- **Secrets are encrypted** in the database (Fernet, key from the host `SECRET_KEY` or `MESSAGING_VAULT_KEY`). They are never returned
  by the API, never logged, never in an export. A blank token box keeps the saved token.
- **Send a bill** (cashier, manager, admin) to the number on the bill (WhatsApp) or to a linked Telegram chat.
- **Send an offer/discount** (admin) only to customers who agreed (opt-in). WhatsApp agreement is recorded by the shop with the user and
  time; Telegram agreement only comes from the customer linking their own chat with a one-time code; `STOP` switches Telegram off.
- **Help**: a request with a diagnostics bundle (channel states and recent errors, never tokens, message text or whole numbers), emailed
  to `MESSAGING_SUPPORT["email"]`, stored as a ticket, with WhatsApp / phone / email contact options. **Paid setup** request: the shop asks
  us to create the Meta app with them.
- **Udhaar reminders** (admin): a Money owed tab lists customers who owe and sends a polite reminder with the amount. Once a day per customer at most.
- **Plan lock**: feature key `messaging`. Without it nothing can be connected or sent; Help still works. Dropping the plan stops sending.
- **Pause / Disconnect**: Pause keeps the credentials; Disconnect deletes them.
- Fails closed: not connected, paused or plan off means nothing leaves. A dead token (Meta 190/102/200/10, Telegram 401/404) stops the
  channel and shows the fix; a bad recipient does not.

## Not in v1
Receiving customer replies and delivery receipts on WhatsApp (needs a public https webhook; shop PCs have none). Telegram linking uses
polling (`getUpdates`) while the link code is on screen, so no tunnel is needed.

## Install (in a host)
1. Put `modules/messaging/` in the host's `modules/` folder; add `"dsp_messaging.django_app"` to `INSTALLED_APPS`; `pip install cryptography`.
2. Mount: `path("api/messaging/", include("dsp_messaging.django_app.urls"))`.
3. Settings (`MESSAGING_*`): `AUDIT_SINK`, `FEATURE_CHECK`, `INVOICE` (id -> invoice dict with lines), `CUSTOMERS` (q -> [{name, phone}]),
   `SHOP` (-> {name}), `DUES` (-> [{name, phone, due_paise}]), `DEFAULT_COUNTRY` ("91"), `SUPPORT` ({email, phone, whatsapp}), optional `VAULT_KEY`, `TRANSPORT` (tests).
4. Route rules and permissions: `messaging.manage` (admin) for everything, `pos.use` for `summary`, `messaging.send` (cashier, manager)
   for `send-invoice`. `python manage.py migrate`.

See API.md and CHANGELOG.md, and SETUP-GUIDE.md (the steps a shop follows, including shops that already have a Meta account).
