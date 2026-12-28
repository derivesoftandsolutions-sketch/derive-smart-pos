# Changelog
## 0.1.0
- First version: lookup, credit notes, partial returns, restock or damaged, udhaar-first refund, return window, audit.

## Refund to store credit
- `refund_method: "credit"` puts the refund on the customer's account (needs a saved customer, else `NEED_CUSTOMER`). A bill paid with store credit is always refunded to store credit. Credit refunds take no cash out of the shift.

## 0.2.0
- Bills paid partly with store credit or a gift card: the prepaid share goes back in proportion (wallet_back_paise, gift_back_paise). Migration 0002.
