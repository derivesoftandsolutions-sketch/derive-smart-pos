# GST (`dsp_gst`)

Working GST reports from the shop's own bills: CGST, SGST and IGST, the tables of GSTR-1 and a GSTR-3B summary, with a CSV file for each table.

- **Split:** a bill is split by its *place of supply*. Same state as the shop: CGST + SGST (half each, an odd paisa to SGST). Another state: IGST. The place of supply is the customer's state (taken from their GSTIN if they have one), else the shop's own state. It is saved on the bill (`Invoice.place_of_supply`, `Invoice.customer_gstin`), so editing a customer later never changes an old bill.
- **Tables:** B2B (buyer has a GSTIN), B2C large (other state, unregistered, over the limit, ₹1,00,000 since August 2024, a setting), B2C small (the rest, added up by state and rate), credit notes (registered buyers; and large other-state sales), HSN summary (quantity, unit code, value), tax by rate.
- **Credit notes** come from the returns module. Small ones are taken off B2C small; the HSN table is net of returns. Cancelled bills are left out.
- **GSTR-3B:** 3.1(a) taxable outward supplies, 3.1(c) nil rated/exempt, 3.2 other-state sales to consumers.
- **Checks:** shop GSTIN missing, shop state missing, taxed items without an HSN code.
- **Not included:** input tax credit (purchases carry no tax or HSN yet), composition scheme, e-invoice/e-way bill, exports, reverse charge, cess. The reports are not filed from here.

## Wiring (host)
`GST_SOURCE` = a module with `shop()`, `invoices(start, end)`, `notes(start, end)` returning plain dictionaries (this repo: `config/gst_source.py`). The module imports nothing from sales, returns or store. Optional: `GST_AUDIT_SINK`, `GST_FEATURE_CHECK` (plan feature `gst`).

Customers have `gstin` and `state_code` (customers module, migration `0003_gst`); bills have `customer_gstin` and `place_of_supply` (sales migration `0008_gst`). Old bills have neither: they count as the shop's own state and unregistered.

Settings (default off): `enabled` (shows GSTIN and state on the customer form and the buyer on invoices), `filing` (monthly/quarterly), `b2cl_limit_paise`.

## Sending the bills to the CA
Settings → GST page → "Send bills to your CA" (off by default). The CA's name, email and WhatsApp number, and a day of the month (1 to 28).
- The period is the last finished month (or quarter, if filing is quarterly). It is due on the chosen day of the next month.
- **Reminder:** from 2 days before that day until the bills are sent, a banner shows on the admin/manager dashboard (`ca/` status: `wait`, `soon`, `due`, `overdue`, `sent`).
- **The zip:** one PDF per bill and per credit note (cancelled bills are included and marked, but left out of the GST files), `bills-index.csv`, `gst/gstr1-*.csv`, `README.txt`. PDFs are plain text pages made without any library; letters outside the Latin alphabet show as `?`.
- **Email:** sent from the shop's own mail account (`EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD`), with an optional copy to the shop's email. Over 20 MB it refuses and asks for a download. "Email it by itself" sends on the first look at the app on or after the day, at most one try a day.
- **WhatsApp:** the Cloud API cannot send files from here, so the button opens a chat with the CA and the zip is downloaded to attach. "I sent it myself" ends the reminder.
Host: `GST_SOURCE.documents(start, end)` returns the bills and credit notes with everything printed on them. Migration `0002_longer_values`.
