# dsp_giftcards

Gift cards for a shop: sell a card for any amount, accept it as part (or all) of a later bill.

- Off by default (`enabled` setting); plan feature `giftcards`.
- A card has a code like `GC7K-2M9Q-XA`, a balance, an end date (setting `validity_months`, 0 = never) and a history of entries (issue, use, restore, give_back, adjust, void).
- Selling a card is money taken but not a sale (no GST until the card is spent). A card sold at the till counts as cash in the shift.
- The module never imports another module. The sales and returns modules call it through the host hooks in `config/giftcard_glue.py` (`use`, `restore`, `give_back`).
- Money is in paise.

Install: add `dsp_giftcards.django_app` to INSTALLED_APPS (auto-discovered under `backend/modules/*`), then `python manage.py migrate`.
Tests: `python manage.py test dsp_giftcards`.
