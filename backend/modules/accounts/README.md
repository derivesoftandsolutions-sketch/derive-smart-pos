# accounts

Owner setup, sign-in, roles and a deny-by-default permission guard for a local app. Reusable in other projects.

## What it does
- **First run:** `setup/` creates the owner (an admin) once. After that the app always asks for a sign-in.
- **Roles:** `admin` (everything), `manager` (runs the shop, no users, licence, backups or settings), `cashier` (billing only).
  The permission table is data (`core/permissions.py`); hosts add names through `ACCOUNTS_ROLE_PERMISSIONS`.
- **Two doors (development and testing only):** with `ACCOUNTS_DEVELOPER_MODE` on, the front door offers **Sign in as a user** (shop people, as in a real shop)
  and **Sign in as a developer** (the `developer` role: every permission, never shown to the shop, never counted in plan limits, not assignable from the
  People page). The doors never open for the other kind of account. The account is made with `python manage.py create_developer` (refused when the mode is off).
  A shop has the mode off: no developer button, no developer account can sign in.
- **Per-cashier switch:** `can_cancel_bill` (off by default). Changing it is audited and takes effect at the next sign-in.
- **Sign-in:** email + password for everyone, email + PIN for cashiers (counter use). Five wrong tries lock the
  account for 5 minutes; the admin can unlock. Wrong user and wrong password give the same answer.
- **Sessions:** a random token in an HttpOnly, SameSite=Strict cookie (or `Authorization: Bearer`). Only its hash is stored.
  Ends on sign-out, disable, role change, password reset, expiry (12 h) and optionally idle time.
- **Guard (middleware):** every `/api/` call is checked against a rule list. **A route with no rule is refused for everyone.**
  Odd paths (`..`, `//`) are refused. An unsafe call (POST, PUT, PATCH, DELETE) must carry the `X-DSP-Client` header or a Bearer
  token, which a page on another website cannot add.
- **People:** admin adds, disables, resets passwords and PINs, unlocks. Rules enforced in code: one owner who can never be
  disabled, always one active admin, nobody changes their own role, a password the admin typed must be changed at first sign-in,
  plan limits per role (cashier count) through a provider.
- **Audit:** every sign-in, failure, lock, user change and denied call goes to the audit sink (see `modules/audit`). No secret is ever logged.

## Integration later (the web platform's sign-in)
This module is the local sign-in. When the Smart Soft platform's sign-in is linked, only these seams change: `GET session/` (`{needs_setup, developer_mode, user}`),
`POST login/` (`{email, password|pin, mode, as}`) and `AuthGate` (the render-prop the app is wrapped in). The rest of the app only reads `user` and its `permissions`.

## Install into a host project (plug and play)
1. `modules/accounts/backend` on `PYTHONPATH` (the agent does this). Needs Django 5.2. (`django.contrib.auth` need NOT be installed.)
2. `INSTALLED_APPS += ["dsp_accounts.django_app"]`, then `python manage.py migrate`.
3. `MIDDLEWARE += ["dsp_accounts.django_app.middleware.AccountsMiddleware"]` (after CommonMiddleware).
4. `path("api/accounts/", include("dsp_accounts.django_app.urls"))` before any catch-all route.
5. Write the rule list (`ACCOUNTS_ROUTES`): see `config/auth_rules.py` in the agent for a full example. Without a line, a route is refused.
6. Frontend: `modules/accounts/frontend` (edit `ui.js` so it points at your shadcn components) (`AuthGate`, `UsersPage`, `ChangePasswordForm`). The host's Next config must let Turbopack read the folder
   (see `frontend/next.config.mjs`). `AuthGate` is a render-prop: `<AuthGate>{({user, signOut, setUser}) => <App/>}</AuthGate>`.

| Setting | Default | Meaning |
|---|---|---|
| `ACCOUNTS_DEVELOPER_MODE` | `False` | `True` only while developing or testing: adds the developer door (the agent reads `DSP_DEVELOPER_MODE=1`) |
| `ACCOUNTS_ENFORCE` | `True` | `False` only for development: stops blocking (users are still read) |
| `ACCOUNTS_ROUTES` | `[]` | `(path_prefix, methods, permission)`; first match wins; `@public`, `@authenticated` or a permission name |
| `ACCOUNTS_ROLE_PERMISSIONS` | `{}` | extra permissions per role: `{"cashier": ["oil.sell"]}` (additive only) |
| `ACCOUNTS_AUDIT_SINK` | `""` | dotted path of `record(action, *, actor_id, actor_name, target_type, target_id, detail, ip)` |
| `ACCOUNTS_LIMITS_PROVIDER` | `""` (agent: `config.feature_glue.cashier_limits`) | dotted path of a function returning `{"cashier": 2}` (most active accounts per role) |
| `ACCOUNTS_MAX_FAILED` / `ACCOUNTS_LOCK_MINUTES` | `5` / `5` | wrong tries before a lock, and its length |
| `ACCOUNTS_SESSION_HOURS` / `ACCOUNTS_IDLE_MINUTES` | `12` / `0` | session length; idle timeout (0 = off) |
| `ACCOUNTS_MIN_PASSWORD`, `ACCOUNTS_PIN_MIN`, `ACCOUNTS_PIN_MAX` | `8`, `4`, `8` | input rules |
| `ACCOUNTS_COOKIE_NAME`, `ACCOUNTS_COOKIE_SECURE`, `ACCOUNTS_CLIENT_HEADER` | `dsp_session`, `False`, `X-DSP-Client` | set `COOKIE_SECURE` when served over https |
| `ACCOUNTS_API_PREFIX` | `/api/` | only paths under it are guarded; the web page itself stays public |

## Endpoints the host mounts
See `API.md`.

## Known limits
- **Sign-in guessing** is limited per account (lock), not per address. A stranger on the shop LAN could lock the cashier's account by
  guessing wrongly; the admin unlocks it. Per-address limits come with LAN terminals (milestone 2b).
- **Unknown emails** answer in the same way as wrong passwords, but a locked account says it is locked.
- **Manager rights** are a draft (blueprint 7b). Change them in one place: `core/permissions.py` or `ACCOUNTS_ROLE_PERMISSIONS`.
- **No password reset by email** (the shop is offline-first): the admin resets. If the owner forgets the password, the data
  folder owner can reset it with `python manage.py` (command planned).
- **UI parts** come from the host's central shadcn components through one adapter file, `frontend/ui.js`. In another project, point that file at that project's components.

## Tests
`cd agent && python manage.py test dsp_accounts` (pure rules, sign-in, guard, role x route matrix, user management).

## Adding cashiers
The admin adds cashiers on the **People** page (email, starting password, optional PIN, the "can cancel bills" switch). Each row has **Change email**. Everyone changes their own email on the **Account** screen (asks for the password; a PIN-only cashier asks the admin). Assigning a
cashier to a counter (terminal, printer, invoice series) arrives with counters in milestone 2 (blueprint 7d).
For testing only: `python manage.py create_demo_cashier` adds `cashier1` (password `Counter pass 1`, PIN `4826`) once the owner exists.

## Cashier login ids
`POST /api/accounts/cashiers/ {name}` makes a cashier whose login id is made by the system: first name + a 4-digit number + the shop's domain, like `sam0001@rs.com`. The number (`cashier_no`) counts up and is never reused, even when a cashier is switched off. The domain comes from the host (`ACCOUNTS_LOGIN_DOMAIN`, a provider returning "rs.com"; the demo host uses the shop code letters from Store Settings, else the first letters of the shop name). A one-time password is made and shown once; the cashier must choose their own at the first sign-in (`must_change_password`). `GET /api/accounts/cashiers/?name=Sam` previews the next id. `POST /users/<id>/reset/ {"generate": true}` makes a new one-time password.

## Email codes (ported from the ssc-auth plug-and-play module)
Sign-up and recovery use a 6-digit one-time code sent by email (Gmail SMTP with an App Password, or any SMTP service).
- **Owner sign-up** (`ACCOUNTS_VERIFY_OWNER_EMAIL = True` in the host): `POST /setup/` makes the owner but closed; the code is emailed; `POST /verify-email/` opens it. Sign-in before that answers `EMAIL_NOT_VERIFIED` (only after the right password). Module default is `False` (owner signed in at once).
- **Forgot password** for owner, admin and manager: `POST /forgot/` then `POST /reset/` (also signs the person out everywhere and clears the lock). Cashier login ids (sam0001@rs.com) are not real inboxes: the admin resets those from Manage People. Forgot and resend give the same answer whether or not the email exists.
- A code is stored only as a keyed HMAC bound to the person and purpose, works once, burns after 5 wrong tries (`ACCOUNTS_CODE_MAX_ATTEMPTS`), lasts 10 minutes (`ACCOUNTS_CODE_MINUTES`), at most 5 per hour (`ACCOUNTS_MAX_SENDS_PER_HOUR`), 60 s apart (`ACCOUNTS_RESEND_SECONDS`). Callers are limited per address on the Django cache (`ACCOUNTS_PROXY_HOPS` when behind a proxy; use a shared cache with several workers).
- `EmailLog` records what was sent and whether it worked (never the code). `ACCOUNTS_BRAND` names the shop in the emails; `ACCOUNTS_EMAIL_ACCENT` the colour.
- Commands: `python manage.py accounts_send_test_email you@gmail.com`, `python manage.py accounts_cleanup`.
- The code is returned in the sign-up reply as `dev_code` only while `DEBUG` is on and the console email backend is used.
