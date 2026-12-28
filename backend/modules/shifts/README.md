# shifts (dsp_shifts)

Shift and cash drawer. A person opens a shift with a float, the drawer takes and gives cash, and at the end they count it. The module works out what the drawer SHOULD hold; the difference to the count is the shortage or the extra.

- Money in paise. One open shift per person (enforced by the database). A closed shift is never edited; its figures are frozen when it closes.
- Should be in the drawer = float + cash sales + udhaar payments taken in cash + cash put in - cash given back on cancelled bills - cash refunded on returns - cash taken out.
- Counted per person: only that person's bills, payments and returns count (bills by `cashier_id`, udhaar payments by sign-in email, returns by `actor_id`).
- An udhaar bill's part paid now counts as cash (the bill records no method for it). UPI, card and the udhaar part are listed but are not in the drawer.
- A difference needs a written note when it is larger than the allowed difference (default 0).
- Managers (reports.view) see every shift; others see their own.

## Host settings
`SHIFTS_AUDIT_SINK`. Mount at `api/shifts/`. Route rules: everything `pos.use`, settings `settings.manage`.

Reads (no imports of the host): dsp_sales invoices; dsp_customers payments and dsp_returns credit notes when installed.

## Require a shift to bill
Setting `require_shift` (default off, Store settings > POS options). When on, the host's `SALES_BILLING_GATE` (`config.gates.billing_gate`) makes sales refuse a bill with `409 BILLING_BLOCKED` unless the person has an open shift. Sales stays unaware of shifts: it only asks the host hook.
