# Hardware test checklist (shop PC)

Do this once on the real shop computer. Tick each box. If a step fails, write down what you saw and send me that line; I fix only that part.
Tools: the Rugtek receipt printer with its USB cable, the cash drawer plugged into the printer, one phone on the same Wi-Fi, a few test products.

## 0. Before you start (5 min)
- [ ] Update: `cd /home/rs/Pictures/derive-pos && unzip -o ~/Downloads/<latest>.zip && cd backend && source .venv/bin/activate && python manage.py migrate && python manage.py runserver 8001`
- [ ] Web page, in another terminal: `cd /home/rs/Pictures/derive-pos/frontend && npm run dev:lan` (if Node crashes: `rm -rf .next` and start again)
- [ ] Sign in as the owner. Make two test products with a price, a purchase price and stock 10.
- [ ] Paper roll is in, printer switched on, drawer cable plugged into the printer's RJ11 (telephone-style) socket, drawer key turned to "unlocked".

## 1. Printer is found  (Settings > Printer)
- [ ] Plug in the USB cable. Within a few seconds the page shows the printer by itself. Status says **ready**.
  - Says `no_permission`: click the setup script, run it once with sudo, unplug and plug the printer again. Or run `sudo chmod 666 /dev/usb/lp0`.
  - Says `no_driver`: run `sudo modprobe usblp`.
  - Shows nothing: try another USB port or cable; run `lsusb` and send me the line for the printer.
- [ ] Way to send = Auto (or USB). Paper width matches the roll (80 mm or 58 mm). Save.

## 2. Test page
- [ ] Click **Print test page**. A page comes out, letters are readable, nothing is cut off at the right edge.
- [ ] Paper width wrong (text wraps or leaves a big blank)? Change 80/58 and test again. Write the working one: ______

## 3. Paper cut  (the old POS never cut)
- [ ] Click **Save and test cut** with the default (full cut). Paper is cut: YES / NO
- [ ] If NO, try each in turn and tick the one that cuts: full / partial / feed-and-cut / ESC i / ESC m. Working method: ______
- [ ] If it cuts but chops through the last line, raise **feed lines** (try 4, 6, 8). Working number: ______
- [ ] Save the method that works. Print a test page again: it is cut cleanly below the last line.

## 4. Cash drawer
- [ ] Click **Open drawer**. The drawer pops open: YES / NO
- [ ] If NO, try pins in turn: 2, 5, both, DLE (older printers), all. Working choice: ______
- [ ] Close the drawer. Make a **cash** bill on the POS and save it. The bill prints, is cut, and the drawer opens once.
- [ ] Reprint the same bill. It says **DUPLICATE COPY** and the drawer stays shut.
- [ ] Make a **UPI** bill. It prints; the drawer stays shut.
- [ ] Switch the printer off, make a bill. The sale is still saved and a plain message says the printer is not ready (it never blocks a sale).

## 5. Bill looks right
- [ ] Shop name, address, GST number, bill number, date, item lines, total, GST split, payment type, footer, terms.
- [ ] Rupee sign shows as `Rs.` (expected). QR prints and a phone can read it (if QR is on).
- [ ] A long product name wraps and does not overlap the price.

## 6. Phone as a billing counter  (Counters page)
- [ ] The computer and the phone are on the **same Wi-Fi**. The Counters page shows this computer's address.
- [ ] Make a counter, press **Create link**. Open the link on the phone (scan the QR or use WhatsApp). The phone says it is connected.
  - Phone cannot open it: check Wi-Fi; try the address link instead of the `derivepos.local` name (some Android phones cannot use `.local`); the firewall may block port 3010: `sudo ufw allow 3010/tcp`.
- [ ] Open the same link on a second phone. It is refused ("already used").
- [ ] Make a cashier (Manage People), sign in on the phone with that cashier. The Counters page shows the counter **online**.
- [ ] Save a bill on the phone. The counter shows **billing**.
- [ ] Turn on "cashiers sign in only on a connected counter". A cashier on the computer's browser is refused; on the phone it works. Turn it off after.
- [ ] Phone screen locks for a minute and wakes: the counter returns to **online** by itself.
- [ ] Router restart or a new Wi-Fi address: the card says "Address changed: make a new link". Make one and it works again.
- [ ] Ledger > **By counter**: the bills from the phone are under that counter's name, the computer's bills under "No counter".

## 6b. Billing on the phone / tablet (touch)
- [ ] Phone upright: nothing is cut off at the right edge, the page does not slide sideways.
- [ ] Tap an item: it joins the bill. A bar "Review bill" appears at the bottom; tap it and the page jumps to the bill. The bar hides while the bill is on screen.
- [ ] Long item names wrap on two lines in the bill. The minus, plus and cross buttons are easy to hit with a thumb.
- [ ] Charge a cash bill, a UPI bill, a card bill, and an udhaar bill (pick a customer). Each saves and shows the "bill saved" box.
- [ ] Tablet upright and sideways: items on the left, bill on the right when sideways.
- [ ] Scan button on the phone: it opens the **camera scanner**. Over plain Wi-Fi (http) it shows "Take photo of the code": tap it, the phone's camera opens, take a photo of a pack's QR or barcode, and the item joins the bill. Wrong or blurry photo: a plain message, nothing is added.
- [ ] If the page is opened over HTTPS (or on the PC itself as localhost) the Scan button shows a live camera and adds each code by itself. Write what you saw: ______
- [ ] Try a QR label printed by the app and a real pack barcode (EAN). Write which ones read: ______

## 7. Printing from the phone's bill
- [ ] The phone's bill can be printed (the print goes to the shop PC's printer) or at least downloads/shows; write which: ______

## 8. Optional: messaging (only if you already have WhatsApp or Telegram keys)
- [ ] Messaging page: save keys, the test message reaches the owner. Send one bill to your own number.

## 9. What to send back
Send me this filled list. For anything that failed: the step number, what the screen said (a photo is fine), and for printer problems the output of `lsusb` and `dmesg | tail -20` right after plugging the printer in.

## Live camera on phones (HTTPS)
Phones only allow a live camera on HTTPS. On the shop PC use the built page over HTTPS. It is lighter than the development one and does not crash while compiling: `cd frontend && BACKEND_URL=http://127.0.0.1:8001 npm run build` (once, and again after each update), then `npm run start:https`. (`npm run dev:https` is the development version over HTTPS.) It makes its own certificate for this PC's address and prints the addresses to open.
- [ ] Open `https://<pc address>:3010` on the PC, make a counter link (the QR now carries the https address), open it on the phone. The phone warns once: Advanced, Proceed.
- [ ] On the phone, Scan shows a live camera and a pack's QR or barcode adds by itself.
- [ ] If the PC's address changes, `npm run dev:https` makes a new certificate by itself the next time it starts.

## Returns
1. Make a bill, open it in Invoices, press Return items, return one piece with Resell ticked: stock goes up by one.
2. Return another piece with Resell cleared (damaged): stock stays.
3. On an udhaar bill, return an item: the customer's balance goes down by its value and no cash is paid out.

## Shift and cash drawer
1. Shift page: start a shift with the real float you put in the drawer.
2. Make a cash bill and a UPI bill. The page should say the drawer holds float + the cash bill only.
3. Cash out 50 for tea. Close the shift: count the real cash. The result must match to the rupee, or show the exact short/extra.

## Hold a bill
1. On the POS add two items, press **Hold bill**: the bill clears and the button says On hold (1).
2. Make and charge a different bill. Press **On hold (1)**, then **Resume**: the first bill is back with its customer and discount.
3. Resume with items already on the screen: that bill is put on hold automatically and the held one comes back.
4. Reload the page: the held bill is still there (it is kept on this device only).

## Day end
1. Open a shift, make a cash bill and a UPI bill, close the shift with a wrong count.
2. Admin > Ledger > Day end: totals match the bills; the shift row shows Short/Extra; leave one shift open and see the amber warning.
3. Download CSV and open it in a spreadsheet.

## Spend gift
1. Offers > Gifts > New gift: name, worth 600, bill amount 1500.
2. Bill under 1500: no gift. Bill 1500 or more: the gift notice shows at billing, and the saved bill, A4 print and receipt say what was won and its worth.
3. Cancel that bill: the gift stock comes back.

## Automatic spend discount
1. Offers > Coupons > New coupon: code SPEND1500, rupees off 100, smallest bill 1500, switch on Apply by itself.
2. Bill under 1500: nothing. Bill 1500 or more: the billing screen shows 'Spend discount applied', and the bill shows Coupon SPEND1500.

## Require a shift
1. Store settings > POS options > switch on 'Bill only with an open shift'.
2. On a cashier phone: the billing screen says 'Start your shift'; Charge is refused. Open a shift: billing works.

## Reorder list
1. Admin > Ledger > Reorder: items at or below their alert level, grouped by last supplier.
2. 'Copy message' on a supplier, paste into WhatsApp: item and quantity per line.

## POS screen and customer on a bill
1. POS: pick products. Open 'Customer', type part of a name, mobile or email; pick the match. The bar shows the name. 'New' saves a customer (name, mobile, email) and picks it.
2. Charge by cash/UPI/card: Invoices > search the customer's name, mobile or email (searches every date).
3. Udhaar: the Customer bar opens by itself until one is chosen.

## Shift slip
1. Shift page: **Print slip** (open shift), or after closing, or from a closed shift's detail. The slip lists float, cash sales, moves, should-be, counted, EXACT/SHORT/EXTRA and two sign lines.

## Reorder to purchase
1. Ledger > Reorder > **Start purchase** on a supplier: the New purchase form opens with those items, suggested quantities, last costs and that supplier.
2. Change quantities as the goods arrive, then Save purchase: stock goes up.

## Loyalty points
1. Offers > Loyalty: switch on, set the rules (for example 1 point per 100 rupees, 1 point = 1 rupee, at least 50 points, at most 50% of a bill), Save rules.
2. POS: pick a customer, make a 1500 rupee bill. The saved bill says 'Points earned 15'. The same line is on the A4 print and the receipt.
3. Next bill, same customer: open Customer, the points box shows the balance; 'Use N' takes it off the total. After saving, the balance drops and the new points come in.
4. Invoices: cancel that bill. The customer's points go back to what they were.

## Store credit
1. Customers → open a customer → Receive payment ₹1,200 (more than they owe): the account shows "₹1,200 advance".
2. POS: add items, choose the customer, press **Credit** under Payment: it shows the store credit and what is left after the bill. Charge. The account drops by the bill.
3. Cancel that bill: the credit comes back.
4. Returns: refund a normal bill "Add to store credit": the customer's advance grows; the shift's cash does not change.
5. Day end: the bill shows under "Store credit", not Cash.

## Weighing scale
Without a scale: Store Settings → Scale → switch on, Connection "Test scale on the screen", Save, pin Onion/Tomato/Wheat (products sold by kg). On the POS screen use the test-scale buttons.
With a real scale (Chrome or Edge on the billing computer):
1. Plug in the scale (USB, or RS-232 with a USB adapter). Note the COM port in the scale's manual: baud/data bits/parity/stop bits.
2. Store Settings → Scale: Connection "Real scale", enter the port settings, Save. In "Test the scale" press **Connect scale** and choose the port.
3. Put 1 kg on the scale. The weight must show and say "Steady". "What the scale sends" lists every line: if they say "not understood", change the scale type or baud rate (or use a custom pattern) until they are understood. Write down the raw lines for support.
4. POS: put 1 kg of onion, tap Onion. Add 2 kg tomato: "To give a name" shows 2.000 kg, tap Tomato. Take something off: the warning shows.
5. If the scale stays silent, set the "ask-for-weight command" from its manual (for example `W\r\n`).

## Scale helper (tablet or phone), pack labels, customer screen
Helper: Store Settings → Scale → Connection "Scale on another PC, via the helper" → Save → Make helper token (copy it). On the scale's PC: `pip install pyserial`, `python tools/scale-helper/scale_helper.py --list`, then `python tools/scale-helper/scale_helper.py --server http://<POS PC address>:8001 --token <token> --port COM3`. Open the POS on the tablet: the weight shows. Unplug the scale or stop the helper: the panel says "No data" within about 5 seconds. No scale yet? Add `--simulate` instead of `--port`.
Pack labels: give the product a 5-digit barcode (for example 00012). POS: tick "Weigh packs and print labels", put a pack on the scale, tap the item, choose Barcode or QR, Print. Then scan the label at the till: the product is added with the pack's weight. Check that your label printer feeds one label per page at the chosen size, and that your scanner reads the EAN-13 label.
Customer screen: POS → "Customer screen" opens a window; drag it to the monitor facing the customer. It shows the scale weight, the items, the total and "Thank you" after a bill is saved. It works only in the same browser as the POS.
