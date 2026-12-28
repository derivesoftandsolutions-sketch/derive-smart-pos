# loyalty

Points a customer earns on bills and uses as a discount on later bills.

- **Earn:** `earn_per_100` points for every 100 rupees of the bill total (after discounts), worked out on the paise and rounded down. Only bills that have a customer earn.
- **Use:** the cashier picks a customer and enters points; one point is worth `point_value_paise`. A bill may use at most `max_redeem_bp` of its discountable amount (after offers, coupon and typed discount), never more than the balance, and not fewer than `min_redeem` at a time. The server refuses what the screen should not have sent (409 with a plain message).
- **Cancel:** cancelling a bill takes back the points it earned and returns the points it used, once.
- **Ledger:** `Entry` rows are never edited or deleted; `Member.balance` is their sum. A manager can add or remove points with a written reason (`adjust`); the balance never goes below 0.
- **Switch:** off by default (`enabled`), and the plan feature `loyalty` can lock it.
- Not covered yet: a partial return does not take points back.

Plug in: add `dsp_loyalty.django_app` to INSTALLED_APPS, set `LOYALTY_AUDIT_SINK` and `LOYALTY_FEATURE_CHECK`, mount `path("api/loyalty/", include("dsp_loyalty.django_app.urls"))`, add the route lines from `config/auth_rules.py`. The `sales` module reaches it only through the host's `config/loyalty_glue.py` (`SALES_LOYALTY`): `quote`, `settle`, `reverse`. Without the module installed the glue does nothing.
