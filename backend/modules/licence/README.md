# dsp_licence

The shop's side of the subscription. The owner types an activation key once (Subscription page); the POS then checks in with the developer's server (when the app is opened and a check is due, every 6 hours, or "Check now") and keeps the signed licence it gets back.

- The licence is trusted only if its signature matches the developer's public key (`DSP_LICENCE_PUBKEY`) **and** it names this computer. A copied or edited licence is refused.
- Works offline: the last good licence keeps working. After the end date there are extra days (set by the developer), then the paid features lock; basic billing never stops.
- A paused shop loses its paid features at the next check.
- With no activation at all, everything stays on (own use / testing) unless `DSP_LICENCE_REQUIRED=1`.
- Messages from the developer appear on the dashboard and the Subscription page; reading one is reported back.
- Tells the developer only a few numbers: bills in 30 days, users, products, last bill date. No names, amounts or customers.
- Settings (environment): `DSP_CONTROL_URL`, `DSP_LICENCE_PUBKEY`, `DSP_LICENCE_REQUIRED`.

`config/features.allowed(key)` asks this module. Tests: `python manage.py test dsp_licence`.
