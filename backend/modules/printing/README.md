# printing

Prints a saved bill on the shop's receipt (thermal) printer, opens the cash drawer, and prints a test page. The receipt is built as ESC/POS bytes by hand (`core/escpos.py`, no printer library), and the same rows give a plain-text preview.

- Ways to send: `usb` (write to `/dev/usb/lp*`), `cups` (`lp -d NAME -o raw`, arguments as a list, never a shell string), `network` (raw TCP, port 9100), `auto` (first USB printer, else the print queue). A Windows print-spooler way comes with the desktop app.
- Paper 80 mm (48 letters a line) or 58 mm (32). Only plain letters are sent; the rupee sign prints as `Rs.`.
- A bill that was printed before comes out marked DUPLICATE COPY and never opens the drawer again. Extra copies are always marked duplicate.
- The drawer opens for a cash bill that is printed for the first time (pin 2, pin 5, or both).
- Every attempt is kept in `PrintLog` (ok or not, and why). A printer problem returns HTTP 502 with a plain message; it never stops a sale.
- A cashier can print only their own bills (same rule as the invoice list).

Needs the `sales` module. Plug in: add `dsp_printing.django_app` to INSTALLED_APPS, set `PRINTING_AUDIT_SINK`, mount `path("api/printing/", include("dsp_printing.django_app.urls"))`, add the route lines from `config/auth_rules.py`.
On Linux the USB device needs permission once: `sudo chmod 666 /dev/usb/lp0` (or add the user to the `lp` group).

## Cutting and the cash drawer
- Cut method is a setting (`cut_mode`): full (`GS V 0`, default), partial, feed-and-cut (`GS V 66 0`), or the older `ESC i` / `ESC m`. Many cheap printers (Rugtek among them) ignore `GS V 66 0`, which is why the old POS never cut. `feed_lines` blank lines move the paper to the blade first. "Save and test cut" tries a method without printing a receipt.
- Drawer signal (`drawer_pins`): `2`, `5`, `both`, `dle` (older printers) or `all`.
- Finding the printer: `GET devices/` also returns `detected` (USB devices that say they are printers, read from /sys/bus/usb) and `status` (`ready`, `no_permission`, `no_driver`, `none`). The page polls it, so a printer plugged in shows up by itself. `GET setup-script/` returns a one-time Linux script (udev rule + `modprobe usblp`). Windows and macOS come with the desktop app (print spooler).
- No driver is downloaded from the web: a thermal printer needs none, because the app sends the printer's own ESC/POS commands.

## Slips
`POST slip/ {title, items}` prints a short text slip (a shift summary, for example) with the same cut setting as a receipt. Items are `{left, right}` pairs, `{rule: true}` or `{text, center, bold}` (at most 80). Plain text only: a slip never carries printer commands and never opens the drawer.
