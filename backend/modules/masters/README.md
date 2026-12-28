# masters

Brands, units, tax rates (GST slabs with an optional HSN) and currencies. Pure rules in `dsp_masters/core`, Django parts in `dsp_masters/django_app`.

Add to the host:
- `INSTALLED_APPS += ["dsp_masters.django_app"]`, `path("api/masters/", include("dsp_masters.django_app.urls"))`
- `MASTERS_AUDIT_SINK = "dsp_audit.django_app.sink.record"` (optional)
- `ACCOUNTS_ROLE_PERMISSIONS` adds `masters.view` (all roles) and `masters.edit` (manager); admin has everything
- route rules for `/api/masters` (see `config/auth_rules.py`)

Test: `python manage.py test dsp_masters`. Endpoints: see API.md.
