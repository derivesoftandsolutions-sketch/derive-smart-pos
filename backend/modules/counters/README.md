# counters

Billing counters: the owner makes a **link** for each phone, tablet or monitor; the device opens it once and is **paired** to that counter; the cashier then signs in with their own email and password. The owner watches which counters are connected, who is on each, and whether they are billing right now.

- **Link**: a random secret in the address (`/connect/<secret>`). Only its hash is stored, so it is shown once (QR, copy, WhatsApp, share). It works for 24 hours and for ONE device: the first device to open it gets a secret cookie (`dsp_device`, HttpOnly) and the link is then bound to that device. Another device opening the same link is refused ("already used"). A new link, or Disconnect, cuts the old device off.
- **Daily use** (checkbox): the device stays paired every day until the owner disconnects it. Without it the pairing ends at midnight (shop time).
- **Rule "cashiers sign in only on a connected counter"** (off by default): the accounts module calls `ACCOUNTS_LOGIN_GATE` (`config.gates.login_gate`) after the password is right and before the session starts. Owner and managers are never blocked.
- **Live view**: the cashier screens call `POST heartbeat/` every 15 s. Status: `not_connected`, `expired`, `offline` (silent for 45 s), `online`, `billing` (a bill saved in the last 3 minutes); "today" figures are that cashier's bills today (reads `dsp_sales`).
- **Plan limit**: the number of switched-on counters may not pass `COUNTERS_MAX` (or `COUNTERS_LIMIT_PROVIDER`, e.g. from the licence). `features.py` lists it as the number feature `counters`.
- Reaching the link from a phone: the computer must be on the same Wi-Fi, and the web page must listen on the network (`npm run dev:lan` / `npm run start:lan`). The Counters page suggests this computer's Wi-Fi address; the owner can type another (a fixed address or a name).

Needs `sales` (read only). Plug in: add `dsp_counters.django_app` to INSTALLED_APPS, `COUNTERS_AUDIT_SINK`, `COUNTERS_FEATURE_CHECK`, `COUNTERS_MAX`, mount `api/counters/`, add the route lines and `counters.manage` for the manager (config), and set `ACCOUNTS_LOGIN_GATE`.

## Finding the computer: address or name
- The Counters page always shows the computer's address now. Each link remembers the address it was made with (`link_base`); when the network changes the card says "Address changed: make a new link".
- **Use a name** (setting `use_name`, `host_name`, default `derivepos`): links carry `http://derivepos.local:<port>/connect/...`, so they survive a changed address. `django_app/mdns.py` announces the name with the optional `zeroconf` package (in requirements.txt) and re-announces when the address changes (checked every 20 s). It starts with `runserver` (or `COUNTERS_MDNS_FORCE=1`), never in tests; `COUNTERS_MDNS=0` turns it off; `COUNTERS_WEB_PORT` (default 3010) is the web page's port. The link dialog also offers the address link, because some phones (Android) do not resolve `.local` names.
