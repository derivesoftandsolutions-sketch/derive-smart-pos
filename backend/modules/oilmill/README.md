# oilmill (`dsp_oilmill`)

The oil mill POS: pressing batches today; filling, packing materials, job work, expeller charges, board price and loose oil sale follow.
Plan feature key: `oilmill` (tick it per plan or as a shop's extra feature in the developer console).

Step 1 (this version)
- Settings, both OFF by default: `enabled` (the mill) and `loose_sale` (oil sold loose by quantity or rupee amount). Loose sale only counts while the mill is on. The server refuses a loose sale while its switch is off (`service.require_loose_sale()`, used by the till's loose-sale endpoint when it is built).
- Pressing batch: seed out of stock; oil (and optional cake) into stock, through the catalog's own `adjust_stock` (reason `production`). Cost of one unit of oil = (seed cost - cake worth) / oil quantity, saved as the oil product's cost.
- Cancel puts stock back (reason `correction`); refused when the oil is already sold. A batch is never deleted.

Money in paise, quantities in milli-units. Imports `dsp_catalog` like the purchases module does; nothing else.
Host glue: `OILMILL_AUDIT_SINK`, `OILMILL_FEATURE_CHECK`, permission `oilmill.manage`.
