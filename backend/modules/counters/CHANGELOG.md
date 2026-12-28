# counters changelog

## 0.1.0
- Counters: link + QR, one-device pairing, daily use, live status, plan limit, optional "sign in only on a connected counter" rule.

## 0.2.0
- Address changed warning per counter; "use a name" (derivepos.local via zeroconf) so links survive a changed network address; address link offered as a fallback.

## 0.3.0
- A device that just connected, or is waiting on the sign-in page, shows as online (waiting for a cashier) instead of offline: the claim and the sign-in page's `GET device/` count as signs of life. The counter row has `signed_in`.
- `GET <id>/link/` gives back an unused link (so its QR can be shown again). The secret is kept only until a device uses the link, then cleared (migration 0003).
