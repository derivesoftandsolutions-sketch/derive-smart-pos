# Derive POS: structure and module roadmap

We rebuild the logic for our own needs (many kinds of shops, offline, signed licence). The old oil-shop POS
(`integrated-tauri-working`) is only a reference for screens and rules. Nothing is copied as it was.

## Where things live
```
backend/
  config/            settings, URLs, auth_rules.py (every endpoint needs a line)
  modules/<name>/    one Django package per module (dsp_<name>) + README, API.md, CHANGELOG.md, tests
  data/              database and secret key (not shipped)
frontend/src/
  app/(auth)/auth                 sign-in
  app/(admin)/admin/<screen>      list page, add/, edit/[id]
  app/(cashier)/cashier/<screen>  dashboard, pos, invoice, message
  modules/<name>/                 api.ts, types.ts, components/  (one folder per module)
  components/{ui,shared,admin,auth,themes,providers}   shared pieces only
  lib/ (api, motion, nav, utils)  store/ (zustand)  hooks/  types/
```
Rules: money in whole paise, quantities in milli-units, no floats; stock only by movements; things are hidden, never
deleted; no file over 800 lines; shadcn components only; animation only from `lib/motion.ts`; every limit is a setting with a default.

## Business model and build order
Subscription based. We first finish a complete **basic POS** that every plan includes (Part A). Paid **features and add-ons**
(Part B) are built afterwards on top of it and switched on by the plan (the signed licence lists the features; the feature
registry already exists in the accounts module).

### Part A: basic POS (every plan)
| # | Step | Backend | Screens | Status |
|---|------|---------|---------|--------|
| 0 | Sign-in, people, roles, audit | accounts, audit | auth, manage-cashiers, account | done |
| 1 | Masters: brand, unit, tax, currency | masters | brand, unit, tax, currency | done |
| 2 | Categories | catalog | category | done |
| 3 | Products CRUD: brand, category, unit, tax, HSN, price, barcode, opening stock; stock in and out | catalog (linked to masters) | products, products/add, products/edit/[id] | done |
| 4 | Shop details for the bill: name, address, phone, GSTIN, state, footer, terms | store | store-settings, terms | done |
| 5 | Billing screen: search or scan, cart, quantity, discount, GST, payment (cash, UPI, card), save, stock goes down | sales | admin/pos, cashier/pos | done |
| 6 | Invoices: number series, list, view, reprint, cancel (with reason) | sales | invoice, cashier/invoice | done (Print receipt, Print A4/PDF and Cancel on each bill) |
| 7 | Printing: receipt (thermal) and A4 PDF | printing | printer-settings | done (USB, print queue, network; cash drawer; duplicate copies; auto-print. Windows spooler later) |
| 8 | Basic dashboard: today's sales, profit, low stock, 7-day chart, best sellers, recent bills | sales (`summary/`) | dashboard, cashier/dashboard | done |

Part A is done when a shop can add products, sell them, print the bill and see today's sales, with nothing else switched on.

### Part B: features and add-ons (by plan)
Each one is built as its own module and registered as a feature, so the plan decides whether it appears.
| Feature | Backend | Screens |
|---------|---------|---------|
| Variants, batches, packing materials, oil expeller charges (oil shop pack) | catalog (extended) | variants, batch, packing-materials, oec |
| Customers and credit (udhaar) | customers (+ sales `pay: credit`) | customers, cashier/customers, Udhaar in POS: done (credit limit, part payment now, payments later, manager corrections, dashboard "to collect"). Still to do: reminders by message, per-bill settlement, customer-wise reports |
| Offers and draws | offers | offers/* |
| Messages, Telegram, WhatsApp | messages, messaging | messages (team chat): done. messaging (WhatsApp + Telegram for the shop's own customers: own credentials, encrypted, test message, bills, opt-in offers, Help and paid-setup requests, plan lock): done (admin/messaging). Later: customer replies and delivery status through a central relay, one-click Meta Embedded Signup (needs Tech Provider approval), udhaar and supplier reminders |
| Reports and exports | reports | ledger: done (by day, by product, CSV). Expenses (rent, electricity monthly or per unit, labor, transport, water, own extras) come off the profit: Ledger, tab Add Expenses. Still to do: by cashier, by payment, stock and purchase reports, expenses per day |
| Several counters and invoice series | sales (extended) | settings |
| Licence, activation, backup, business packs | licence, backup, packs | developer plan simulator |

## Open decisions (defaults chosen, all changeable as settings)
- Manager permission table is a draft; the owner confirms it.
- Invoice series: one per counter, 8 characters by default, 16 maximum (GST limit); the CA still has to confirm.
- Logo: placeholder "D" until the SVG is supplied (one file: `components/shared/Logo.tsx`).

## Shared building blocks (reuse, do not rewrite)
- QR: `frontend/src/lib/qr.ts` (make QR), `components/shared/qr/{QrCode,QrLabelDialog}` (show, print, download labels). Any module (batches, customers, invoices) passes its own text.
- Printing: `lib/printHtml.ts`. Hand scanner: `hooks/useScanner.ts` (the POS billing screen will use it with `findByScan`).

## Profit design (ledger and dashboard, steps 5 to 8)
- A product's cost, MRP and price are today's values. Every invoice line must COPY the selling price and purchase price at the moment of sale, so old profit never changes when a price is edited later.
- Dashboard: total sold (sum of invoice totals) and profit (sum of line selling price minus line purchase price, times quantity). Lines for products with no purchase price count as sold but are listed as "profit unknown".
- Open decision: with GST, profit is worked out on the price before GST. Default: sale price without GST minus purchase price as typed. Changeable later.

## Billing screen (step 5, screen part)
- `modules/pos`: search (server side), category chips, list and picture view, scan mode and hardware scanner, cart, bill totals, discount, payment (cash with change, UPI QR from the shop UPI id, card).
- `lib/billing.ts` holds the bill maths (GST after discount, shared over lines). The backend sales module must repeat it exactly and its tests must match.
- Scanner and picture view are plan features: switched in Store Settings, locked by the plan. They stay visible and disabled. Try the locked look with `DSP_LOCKED_FEATURES=pos_scan,pos_image_view`.
- Not done yet: the Charge button (saving the invoice, stock down, invoice number), customer details, printing.

## Sales (steps 5 and 6)
- `modules/sales`: the server recomputes every bill from product records; the screen only previews. Stock, invoice number and bill are one transaction.
- Bill numbers: prefix + running number (default INV00001), set in Store Settings, POS options tab. Does not restart each financial year yet (open decision for the CA).
- Total is exact to the paisa; there is no round-off line yet (open decision).
- Time zone is Asia/Kolkata by default (`DSP_TIME_ZONE`), so "today" on the Invoice page is the shop's day.

- Done: daily targets/announcements (tick rent or own targets such as a shop loan; dashboard card and ledger show achieved or "less to achieve").
- Done: system font stack (no Google Fonts fetch), `npm run dev:safe`.
- Done: purchases and suppliers (new Purchases page: list, new purchase, suppliers). Next ideas: offers/discounts, messages (udhaar and supplier reminders), by-cashier reports.
- Done: reseller / manufacturer setting, production entries, Profit and loss card with period filter (Today, Yesterday, Last 7 days, custom), glowing locking buttons.
- Done: Counters page (link + QR per phone/tablet/monitor, one-device pairing, daily-use option, live "who is connected and billing", plan limit, optional rule that cashiers sign in only on connected counters). Email-code sign-up and forgot password (Gmail), .env made on first start. Cashier login ids (sam0001@rs.com) with one-time passwords and a forced first password change; chat between owner, managers and cashiers with pictures. Link addresses: warning when the network address changes, steady name (derivepos.local). Ideas next: bills tagged with the counter, per-counter report, HTTPS on the shop network.
- Done: printer cut method choice + cut test, drawer signals, USB printer auto-detect with set-up script. Windows spooler/driver-free set-up comes with the desktop app.
- Done: ledger "By cashier" (sales, payment split, cancelled, profit per cashier, CSV).
- Done: gifts tab in Offers (name, picture, per-product/category rule, stock, create/edit/delete, shown at billing and on the bill).
- Done: offers (percent, rupees off, buy X get Y free), coupons, cashier discount limit; Charge/Print buttons now lock against double clicks.

- Done: sign-up from the web page for new people ("Create an account"): email code, then the owner approves as manager or admin in Manage People. Cashiers are never self-service; the admin makes them. Later idea: a badge on Manage People when requests wait.

- Hardware test checklist for the shop PC: `docs/HARDWARE-TEST.md` (printer cut/drawer, phone counters). Waiting for the real results.

- Phone and tablet cameras are the scanner (live where HTTPS, photo mode over plain Wi-Fi). Only the PC needs a hand scanner. HTTPS on the shop network would make the live camera work everywhere.

## Returns & exchange (done)
Credit notes (CN00001...), partial and repeated returns, restock or damaged, udhaar taken off first, return window setting, ledger shows returns and net sales. Exchange = return + new bill.
Later: print the credit note (waits for the printing module), store credit / gift card as a refund method, loyalty points.

## Shift & cash drawer (done)
Open with a float, cash in/out, close with a count (notes and coins), the difference and a note, history for managers. Later: a day-end report across all shifts, a shift required before billing (a setting), print the shift slip (waits for printing).

## Hold bill (done)
Put a bill aside and bring it back; kept on the device (up to 20). Later: hold on the server so another counter can resume it.

- DONE: Day-end report (Admin > Ledger > Day end): sales by payment type, returns, cash-drawer shifts with short/extra, CSV.
