# Scales (`dsp_scales`)

Weigh loose items (vegetables, masala, flour, metal) straight into the bill with a USB or RS-232 scale.

- **Backend (this module):** keeps the shop's scale settings only: on/off, mode (`basket`, `single`, `both`), connection (`serial` or `simulator`), scale type, unit, port settings, steady-weight rules and up to 12 pinned loose items. Plan feature `scales`.
- **Browser (`frontend/src/modules/scales`):** reads the scale through Web Serial (Chrome or Edge, https or localhost). USB scales that show up as a COM port and RS-232 scales (with a USB adapter) are the same thing to the browser.
  - `logic.ts` pure code: line parsers, steady-weight, basket sums. Tested with `npm run test:scales`.
  - `serial.ts` the port; `simulator.ts` an on-screen test scale; `scale.store.ts` the live weight.
- **Weights** are whole grams = milli-kilos, the bill's own unit for kg products. Products sold by `g` get grams × 1000.
- **Basket mode:** to give a name = weight on the scale − grams already given to a product on this bill. Deleting a weighed line puts its weight back to "to give a name". If weight is taken off, a warning shows.
- **One by one:** the whole steady weight goes to the tapped item; the next item is blocked until the scale is back to nearly empty.
- **Audit:** the bill's `invoice.created` entry keeps `scale: [{product_id, grams}]` for weighed lines.

## Scale helper (tablets and phones)
A tablet's browser cannot open a COM port. `tools/scale-helper/scale_helper.py` runs on the PC the scale is plugged into, reads the port with the settings chosen in Store Settings → Scale, and sends the raw lines to `POST /api/scales/live/` (header `X-Scale-Token`). Screens set to Connection "helper" collect new lines with `GET /api/scales/live/?after=<seq>` about three times a second and parse them in the browser, so the scale type, unit and steady-weight rules are the same as for a scale on the computer itself. Only a hash of the token is stored; a new token stops the old one. The server keeps the latest 30 lines (one row, `Live`).

## Pack labels
A pack is weighed once and a label stuck on it. Barcode labels are EAN-13: `20` + the product's 5-digit barcode + weight in grams (5 digits) + check digit. The weight is in the code, the price is not, so the bill always uses today's rate. QR labels carry `W|<product code>|<grams>`. Scanning either at the till adds the product with the pack's weight (`useScanToCart`). Barcode drawing is checked against an independent encoder.

## Customer screen
`/customer-display` is a window for the monitor facing the customer. The billing screen sends it the weight, the items and the total through `BroadcastChannel`, so it works only in the same browser and nothing leaves the computer.
