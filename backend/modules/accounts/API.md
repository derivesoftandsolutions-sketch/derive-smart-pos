# accounts API

All bodies and answers are JSON. Unsafe calls need the header `X-DSP-Client: <anything>` (or `Authorization: Bearer <token>`).
Errors: `{"ok": false, "code": "...", "message": "..."}`; the guard answers `{"error": "...", "code": "LOGIN_REQUIRED|FORBIDDEN|PASSWORD_CHANGE_REQUIRED|CLIENT_HEADER_MISSING|BAD_PATH"}` (401, 403, 403, 403, 400).

## GET session/   (public)
```json
{"needs_setup": false, "auth_enforced": true,
 "user": {"id": "…", "email": "ravi@shop.com", "display_name": "Ravi", "role": "cashier", "is_active": true, "is_owner": false,
          "can_cancel_bill": false, "has_pin": true, "must_change_password": false, "locked": false,
          "last_login_at": "…", "created_at": "…", "permissions": ["pos.use", "printing.view"]}}
```
`user` is `null` when nobody is signed in. An owner's `permissions` is `["*"]`.

## POST setup/   (public, works once)
`{"email": "owner@shop.com", "display_name": "Sharma", "password": "…"}` → `201 {"ok": true, "user": {…}}` and the session cookie. Later calls: `409 SETUP_DONE`.

## POST login/   (public)
`{"email": "ravi@shop.com", "password": "…"}` or `{"email": "ravi@shop.com", "mode": "pin", "pin": "4826"}` (cashiers only)
→ `200 {"ok": true, "user": {…}}` + cookie. `401 INVALID_CREDENTIALS`, `423 LOCKED`.

## POST email/   (signed in)
`{"password": "…", "email": "…"}` → `200 {user}`. Own email only. Asks for the password (wrong tries count towards the lockout; `401`, `423`). `400 NO_PASSWORD` for a PIN-only cashier, `400` same email, `409 EMAIL_TAKEN`. Sessions stay. Audited as `auth.email_change_failed` / `user.email_changed`.

`POST login/` also takes `"as": "user" | "developer"` (default user). The developer door works only while developer mode is on and only for the developer account; the user door refuses it. `GET session/` includes `developer_mode`.

## POST logout/   POST password/
`password/`: `{"current": "…", "new": "…"}` → `200`. Other sessions of that person end.

## GET users/   (`users.manage`)  →  `{"users": [{…}], "limits": {"cashier": 2}}`
## POST users/   (`users.manage`)
`{"email", "display_name", "role": "admin|manager|cashier", "password"?, "pin"?, "can_cancel_bill"?}` → `201`. `402 PLAN_LIMIT`, `409 EMAIL_TAKEN`.
## PATCH users/<id>/   (`users.manage`)
Any of `{"display_name", "email", "role", "is_active", "can_cancel_bill"}`. `email` changes another person's sign-in email (not your own, not the owner's); their sessions and PIN stay. `400 LAST_ADMIN`, `400 FORBIDDEN_CHANGE`.
## POST users/<id>/reset/   (`users.manage`)   `{"password"?, "pin"?}`   POST users/<id>/unlock/   (`users.manage`)

## Permission names (default table)
`licence.view licence.manage printing.view printing.print printing.manage audit.view users.manage pos.use catalog.view catalog.edit
discounts.apply bills.cancel reports.view backup.manage settings.manage`

### Cashiers (users.manage)
- `GET /api/accounts/cashiers/?name=Sam` -> `{domain, number, login_id}`
- `POST /api/accounts/cashiers/ {name, can_cancel_bill?}` -> 201 `{user, password}` (password shown once)
- `POST /api/accounts/users/<id>/reset/ {generate: true}` -> `{user, password}`
Users now carry `cashier_no`.

### Email codes (public)
- `POST /api/accounts/setup/` with verification on -> 201 `{verify: true, email, sent, expires_minutes, dev_code?}` (no session yet)
- `POST /api/accounts/verify-email/ {email, code}` -> `{verified: true}`. Errors: CODE_WRONG, CODE_EXPIRED, CODE_LOCKED 429, ALREADY_VERIFIED 409
- `POST /api/accounts/resend/ {email}` -> `{sent: true}` (same whether or not the account exists); TOO_SOON 429
- `POST /api/accounts/forgot/ {email}` -> `{sent: true}` always; `POST /api/accounts/reset/ {email, code, new_password}` -> `{reset: true}`
- Login: 403 `EMAIL_NOT_VERIFIED` when the owner has not typed the code.


## Request access (new people join an existing shop)
| Route | Who | What |
|---|---|---|
| `POST request-access/` | public | `{email, display_name, password}` -> `{verify: true, email, sent, dev_code?}`. Same answer for a used email. `NO_OWNER` (409) before the owner exists |
| `POST verify-email/` | public | the same code step as the owner's; for a request it ends in *pending* (no session) |
| `GET access-requests/` | `users.manage` | verified people waiting: `[{id, email, display_name, ...}]` |
| `POST access-requests/<id>/` | `users.manage` | `{action: "approve", role: "manager"\|"admin"}` or `{action: "decline"}` |
