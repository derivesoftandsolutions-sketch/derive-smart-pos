# dsp_console

The developer's console: one place to see and run every shop that uses Derive POS. It runs **only on the developer's own server** (`DSP_MODE=control`); a shop's install never has it.

- **Shops**: each gets an activation key (`DSP-XXXX-XXXX-XXXX`) that works on one computer; "move to a new computer" lets it be used elsewhere. Shops are hidden, never deleted.
- **Plans**: name, price, months per purchase, and the features it switches on. Starter plans (Basic, Standard, Pro) are made with price 0 for you to set.
- **Subscriptions and payments**: give a plan (renewal starts after the current one; "today" replaces it), record the money received, cancel an entry. A shop is `new`, `active`, `expiring` (14 days or less), `grace` (ended, extra days), `expired` or `suspended`.
- **Messages**: a notice that shows in the shop's POS, to all shops, one plan, one status (for example everyone whose plan is ending) or chosen shops. Delivered and read counts come back from the shops.
- **Numbers**: shops, paying, ending soon, money this month, year and in all, plan mix, six-month chart, busiest shops.
- **Licence**: a shop's POS calls `POST /api/console/sync/` with its key; the answer is a note signed with an Ed25519 key (plan, features, valid-until, extra days, computer id). The private key is `data/licence-signing.key`: back it up; losing it means re-licensing every shop. The public key is shown under Settings and goes to every shop as `DSP_LICENCE_PUBKEY`.

Run it: `DSP_MODE=control python manage.py runserver 8100` (behind HTTPS on a real server). Tests: `python manage.py test dsp_console`.
