# offers

Automatic offers, coupon codes, and the discount a cashier may give.

- **Offers** apply by themselves at billing, between an optional start and end date. Types: percent off, rupees off each unit, buy X get Y free (every full group of X+Y units has Y free). They apply to everything, chosen categories or chosen products. When several offers fit one line, the one that gives the customer the most wins; they never add up.
- **Coupons** are codes the cashier types. Percent (with an optional largest discount) or rupees off the whole bill, an optional smallest bill, an optional number of uses, optional dates. A coupon works on the bill after the offers. A coupon and a typed discount cannot be used on the same bill.
- **Cashier limit**: the largest typed discount (percent of the bill after offers) a cashier may give. Empty = none. Managers and the owner (`discounts.apply`) have no limit.
- GST is worked out on the discounted price. The `sales` module calls `service.evaluate(lines, coupon, strict=True)` when a bill is saved, so the shop's own rules decide, never the screen. The bill keeps `offer_discount_paise`, `offers` (what applied) and `coupon_code`.
- A coupon use is recorded with the bill (`redeem_coupon`, row-locked so the last use cannot be taken twice); cancelling the bill releases it (`release_coupon`).
- Offers and coupons are switched off, never deleted. Plan feature `offers`: locked = no offers or coupons apply and the manage calls return `403 FEATURE_LOCKED`; billing itself carries on.

Depends on: catalog (the preview reads a product's price and category). Plug in: add `dsp_offers.django_app` to INSTALLED_APPS, set `OFFERS_AUDIT_SINK` and `OFFERS_FEATURE_CHECK`, mount `path("api/offers/", include("dsp_offers.django_app.urls"))`, add the route lines from `config/auth_rules.py`, add `offers.manage` to the manager's permissions. `sales` depends on this module.

## Gifts
A gift is not a price offer: the customer takes an item home. `core.gift_qty` = units bought of the chosen products (or categories) // `buy_qty`, capped by stock. `evaluate` lists the gifts a bill earns; sales calls `give_gifts` inside the bill transaction (locks the gift row) and `release_gifts` on cancel. Pictures are checked and shrunk by `dsp_catalog.django_app.images.process` and kept under the media folder in `gifts/`.

### Spend gifts
A gift can be won by the size of the bill instead of units bought (`trigger: "spend"`, `min_bill_paise`, counted after offers; one per bill). `worth_paise` is what the gift is worth. Earned and given gifts carry `trigger`, `min_bill_paise`, `worth_paise`, so the bill prints "For a purchase of Rs.1500 you won: Steel plate (worth Rs.600)" on screen, A4 and the thermal receipt.

### Automatic spend discounts
A coupon with `auto: true` (needs `min_bill_paise`) applies by itself when no code is typed and the bill, after offers, reaches that amount. If several qualify the biggest discount wins. A typed code replaces it; a typed discount (someone allowed to give one) wins over it. It is saved on the bill like any coupon (`coupon_code`), counts toward `usage_limit`, and is released when the bill is cancelled.
