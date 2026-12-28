# Console API (`/api/console/`, developer's server only)

Public (checks the key itself): `POST sync/` `{key, install_id, version, stats, read:[notice ids]}` -> `{licence:{payload,signature}, notices:[...]}`. Errors: `BAD_KEY` 404, `IN_USE` 409, `SLOW_DOWN` 429.

Everything else needs `console.manage`:
`GET mode/`, `GET/PATCH settings/` (`grace_days`; shows `public_key`), `GET stats/`, `GET/POST plans/`, `PATCH plans/<id>/`,
`GET/POST shops/` (`?q=&state=&archived=1`), `GET/PATCH shops/<id>/`, `POST shops/<id>/subscribe/` `{plan, when: after|now, months?, starts_on?, ends_on?, extra_features?, amount_paise?, method?, reference?}`,
`POST shops/<id>/payment/`, `POST shops/<id>/suspend|resume|unbind/`, `GET shops/<id>/suggest/`, `POST shops/<id>/subscriptions/<n>/cancel/`,
`GET/POST notices/` `{title, body, kind, audience: all|plan|state|shops, plan?, state?, shop_ids?, expires_on?}`, `POST notices/<id>/end/`.
