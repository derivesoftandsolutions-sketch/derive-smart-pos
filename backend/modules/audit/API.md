# audit API

## GET entries/
Query (all optional): `action` (prefix, e.g. `auth.`), `actor` (user id), `since` (ISO time), `before` (seq), `limit` (default 50, max `AUDIT_PAGE_MAX`).
```json
{"entries": [{"seq": 12, "at": "2026-11-13T08:00:00.123456+00:00", "actor_id": "…", "actor_name": "owner",
              "action": "user.created", "target_type": "user", "target_id": "…", "detail": {"role": "cashier"}, "ip": "127.0.0.1"}]}
```
## GET verify/
```json
{"ok": true, "checked": 12, "bad_seq": null, "reason": "", "head_hash": "ab12…"}
```
When damaged: `{"ok": false, "checked": 4, "bad_seq": 5, "reason": "the entry was changed", …}`.

## Python
`record(action, *, actor_id="", actor_name="", target_type="", target_id="", detail=None, ip="")` in `dsp_audit.django_app.sink`.
