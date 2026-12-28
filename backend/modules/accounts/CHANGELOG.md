# accounts changelog

## Unreleased: request access
- New people can sign up from the web page: `POST request-access/` (public, throttled) makes a closed account (inactive, `access_requested`), emails a code, and
  says the same thing whether or not the email is already used. After the code the account is *pending*: sign-in answers `ACCESS_PENDING` (only after the right password).
- The owner or an admin lists pending people (`GET access-requests/`) and approves as manager or admin (plan limits apply) or declines
  (`POST access-requests/<id>/ {action: approve|decline, role}`). The owner is emailed when a verified request arrives; the person is emailed on approval.
- Pending people are not in `users/`. Migration `0005_access_requests`.

## 0.1.0
- Owner setup (once), password and PIN sign-in, lockout, sessions (hashed tokens, cookie or Bearer).
- Roles admin, manager, cashier; per-cashier `can_cancel_bill`; deny-by-default route guard; app-header check for unsafe calls.
- User management with plan limits, last-admin and owner protection, forced first password change; every change audited.
- Screens: setup, sign-in, forced password change, People page.

## 0.2.0
- People sign in with an **email address** instead of a username (migration 0002 renames the field; older plain names become `name@local.invalid` so nobody is locked out).
- `create_demo_cashier` command for testing.

## 0.3.0
- Screens rebuilt with the central shadcn/ui components (adapter `frontend/ui.js`); `AuthGate` takes a `fallback` (the logo loading screen).

## 0.4.0
- Change email: `POST email/` for your own (password asked, wrong tries count to the lockout), `PATCH users/<id>/ {email}` for the admin; `has_password` in the user record; `ChangeEmailForm` and a **Change email** button on People.

## 0.5.0
- Developer role and door (`as: developer`, `ACCOUNTS_DEVELOPER_MODE`, `create_developer` command); `SignInChoice` screen; first-run set-up no longer blocked by a developer account.

## 0.4.0
- Cashier login ids made by the system (sam0001@rs.com), `cashier_no` (migration 0003), one-time passwords, generated reset.

## 0.5.0
- Email-code sign-up for the owner, forgot/reset password, Gmail/SMTP emails, email log, `email_verified` (migration 0004). Ported from the ssc-auth module.

## 0.6.0
- `POST dev-login/` now has one door only: `{"as": "developer"}` (and only while developer mode is on). The one-click demo admin, manager and cashier accounts are gone: those roles always sign in with an email and a password. `{"as": "user"}` answers 403 `NOT_ALLOWED`. Demo accounts made earlier (`demo-*@dev.test`) stay in an old database but have a random password nobody knows; delete them in Manage People if you like.
