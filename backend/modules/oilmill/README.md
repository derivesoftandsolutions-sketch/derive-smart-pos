# oilmill (`dsp_oilmill`)

The oil mill POS: pressing batches today; filling, packing materials, job work, expeller charges, board price and loose oil sale follow.
Plan feature key: `oilmill` (tick it per plan or as a shop's extra feature in the developer console).

Step 4 (this version)
- Board price: today's rate per bulk oil; every change is a new row (history kept) and the oil product's selling price follows it.
- Loose oil sale: `loose/quote/` turns a quantity or a rupee amount into a quantity (amount rounds DOWN, never over-charges) at the board price. Refused unless the owner switched `loose_sale` on. The till adds the quoted quantity to the bill.
- Report: pressing (yield, cost per unit), job work income, pack cost against selling price.

Step 3
- Expeller charge: a rate per kg of seed, per seed product, optionally linked to a no-stock service product the till bills.
- Job work: a customer's own seed is received, pressed (oil and cake recorded) and handed over. The charge is fixed when the seed is received (later rate changes do not touch it). No shop stock moves. The Hand over screen opens the till with the service item and the kg already on the bill (`/admin/pos?add=<product>&qty=<milli>`).
- Console: extra features can be given to one shop when a plan is given.

Step 2
- Packing materials (bottles, cans): stock by the piece with a history, low-stock alert, hidden never deleted. Bought stock updates the piece cost.
- Pack sizes (variants): bulk oil -> pack product (an ordinary pcs product), bottle, per-pack packing/labour/electricity/other, margin. Shows cost and a suggested price; the selling price stays on the product.
- Filling: bulk oil, bottle and pack stock move together; pack cost = oil cost (from a chosen batch or the oil's latest cost) + bottle + charges. Cancel puts it all back (refused when the packs are sold).

Step 1
- Settings, both OFF by default: `enabled` (the mill) and `loose_sale` (oil sold loose by quantity or rupee amount). Loose sale only counts while the mill is on. The server refuses a loose sale while its switch is off (`service.require_loose_sale()`, used by the till's loose-sale endpoint when it is built).
- Pressing batch: seed out of stock; oil (and optional cake) into stock, through the catalog's own `adjust_stock` (reason `production`). Cost of one unit of oil = (seed cost - cake worth) / oil quantity, saved as the oil product's cost.
- Cancel puts stock back (reason `correction`); refused when the oil is already sold. A batch is never deleted.

Money in paise, quantities in milli-units. Imports `dsp_catalog` like the purchases module does; nothing else.
Host glue: `OILMILL_AUDIT_SINK`, `OILMILL_FEATURE_CHECK`, permission `oilmill.manage`.
