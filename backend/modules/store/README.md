# store

The shop's details for the bill: name, address, city, state, pincode, phone, email, GSTIN, UPI id, terms and conditions, and the bill footer.
One profile. GSTIN is checked (format, state code and check character); the GSTIN sets the state, and a different chosen state is refused.

Plug in: add `dsp_store.django_app` to INSTALLED_APPS, set `STORE_AUDIT_SINK`, mount `path("api/store/", include("dsp_store.django_app.urls"))`,
add route lines (`GET` needs `pos.use`, writes `settings.manage`). Imports nothing from the host or other modules.
Used later by the billing, invoice and printing modules to print the bill header and footer.
- store: `business_type` (reseller | manufacturer) in the shop details. Changes the words (Purchase price / Production cost) and adds New production for manufacturers.
