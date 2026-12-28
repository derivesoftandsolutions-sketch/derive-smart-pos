# returns (dsp_returns)

Sales returns and GST credit notes. Take some items of one bill back; the module works out the money from what the bill itself charged, puts the stock back, takes the udhaar part off the customer's account first and pays only the rest out.

- Money in paise, quantities in milli-units. A credit note (`CN00001`) is never edited or deleted.
- Each line's share is rounded from the running total, so the returns of one line always add up to exactly the line.
- Items go back on the shelf (stock up, reason `return`) unless "resell" is cleared for damaged goods.
- A bill can be returned in parts, many times, until every line is used up. Cancelled bills cannot be returned. A window of `return_days` (default 30, 0 = no limit) applies.
- An exchange is a return plus a new bill.

## Host settings
`RETURNS_AUDIT_SINK` (dotted path of an audit function). Mount at `api/returns/`. Route rules: lookup and reading `pos.use`, `POST returns/` needs `bills.cancel`, settings `settings.manage`.

Needs: dsp_sales, dsp_catalog, dsp_customers (the customer statement gets the entry kind `sale_return`).
