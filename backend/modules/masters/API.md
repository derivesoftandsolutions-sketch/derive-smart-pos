# masters API (mounted at `/api/masters/`)

Four lists with the same shape of calls. Nothing is ever deleted: a row is hidden with `is_active: false` (old bills keep pointing at it).
Errors: `{"ok": false, "code", "message"}` with 400 (bad input), 404, 409 (name or code already used, hidden rows count).
Reads need `masters.view` (every role). Brands and units are written with `masters.edit` (manager, admin). Tax rates and currencies
are written with `masters.settings` (admin only).

## GET `<kind>/`   `?active=1` (default) `0` `all`
`kind` is `brands`, `units`, `taxes` or `currencies`. Answer: `{"<kind>": [ … ]}`.
## POST `<kind>/` → `201 {"<singular>": {…}}`      PATCH / GET `<kind>/<id>/`
Send only the fields you change when patching.

| kind | fields | notes |
|------|--------|-------|
| brands | `name` | unique ignoring case |
| units | `code` (1-8 letters, made lower case), `name`, `decimals` (0-3) | `code` cannot change after it is made (`400 CODE_LOCKED`) |
| taxes | `name`, `rate` ("5", "2.5", 18), `hsn` (optional, 4/6/8 digits) | answered as `rate_bp` (500 = 5%) and `rate` ("5"); sorted by rate; at most two decimals; plain digits only |
| currencies | `code` (3 letters, upper case), `symbol`, `name`, `decimals` (0-3, default 2), `is_default` | exactly one default; making another the default moves it; the default cannot be hidden or un-defaulted (`400 DEFAULT_NEEDED`); the first currency becomes the default |

Starting data (migration 0002): units pcs, box, pack, dozen, kg, g, l, ml, m; taxes GST 0%, 5%, 12%, 18%, 28%; currency INR (₹).
Audit actions: `masters.<brand|unit|tax|currency>_created` and `..._changed` (with `{"field": [before, after]}`; a patch that changes nothing writes nothing).

Not yet connected: the catalog module still keeps its own unit and GST lists. Linking products to brand, unit and tax rate comes with the
product-details module (it will also lock a unit's decimals while stock exists).
