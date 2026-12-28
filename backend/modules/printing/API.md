# printing API (`/api/printing/`)

| Call | Who | What |
|---|---|---|
| GET `settings/` | printing.view | `{settings}`: paper_width 58/80, transport auto/usb/cups/network, usb_path, cups_name, net_host, net_port, drawer_pins both/2/5, copies 1..5, auto_print, open_drawer, cut, qr, chars_per_line |
| PATCH `settings/` | printing.manage | any of the above; `400 BAD_SETTING` for a wrong value |
| GET `devices/` | printing.manage | `{usb: [...], cups: [...]}` |
| POST `test/` | printing.manage | prints a test page |
| POST `drawer/` | printing.print | opens the cash drawer |
| GET `preview/<invoice_id>/` | printing.print | `{text, width, duplicate}` |
| POST `print/<invoice_id>/` | printing.print | `{ok, message, duplicate}` |

Printer trouble: `502 {ok:false, code, message}` with code `NO_PRINTER`, `NO_PERMISSION`, `NOT_SET_UP`, `NO_CUPS` or `PRINT_FAILED`. Unknown or not-your-bill: `404 NOT_FOUND`.

- `POST cut-test/` `{mode?}` feeds and cuts with the saved cut method, or with `mode` (full|partial|feed_cut|esc_i|esc_m) to try one; `GET setup-script/` Linux set-up script; `GET devices/` also `{detected:[{vendor_id,product_id,name}], status}`. Settings add `cut_mode`, `feed_lines` (0-15) and drawer_pins `dle|all`.
