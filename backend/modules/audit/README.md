# audit

Tamper-evident audit log. Every entry holds the hash of the one before it, so a changed, removed or inserted
entry in the middle is found by `audit_verify`. Reusable in other projects.

## What it does
- `record(...)`: one function other modules call to append an entry (who, what, which record, details, address).
- Secret-looking detail keys (`password`, `pin`, `token`, `secret`, `key`, `otp`) are always stored as `[hidden]`.
- `GET entries/` (newest first, with filters) and `GET verify/`, plus `python manage.py audit_verify`.
- Append only: the model refuses `save` on an old row and `delete`. Direct database edits are not blocked, they are **detected**.

## Install into a host project (plug and play)
1. Put `modules/audit/backend` on `PYTHONPATH` (the agent does this for every `modules/*/backend`). Needs Django 5.2.
2. `INSTALLED_APPS += ["dsp_audit.django_app"]`, then `python manage.py migrate`.
3. `path("api/audit/", include("dsp_audit.django_app.urls"))` before any catch-all route.
4. Guard those two routes in the host (they show who did what): permission `audit.view` (admin only by default).
5. Other modules write entries through the sink: `from dsp_audit.django_app.sink import record`
   (or name it in their own setting, e.g. `ACCOUNTS_AUDIT_SINK = "dsp_audit.django_app.sink.record"`).

| Setting | Meaning |
|---|---|
| `AUDIT_PAGE_MAX` | most entries one `entries/` call may return (default 200) |

## Rules for callers
- Never pass a secret. The scrubber is a safety net, not permission.
- Money and stock changes should treat a failed `record()` as a failed action (let the exception stop it).
  Event logging (logins) may catch it and carry on.

## Known limits
- Removing the **newest** entries cannot be seen from inside the log. Keep the newest hash (`verify/` shows it)
  somewhere else, for example on the printed day-end report or in the backup manifest.
- Entries are not encrypted. They hold names and actions, no passwords.

## Tests
`cd agent && python manage.py test dsp_audit`
