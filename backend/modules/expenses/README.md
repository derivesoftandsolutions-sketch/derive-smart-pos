# expenses

The shop's running costs, kept as one sheet per month (`ExpenseSheet`, key `YYYY-MM`). Stores only; the `reports` module turns them into profit after expenses.

- Fixed fields: shop rent, electricity (monthly bill), labor, transport, water. Plus up to 20 own-named extra expenses (washroom charges, internet) and up to 20 per-unit electricity rows.
- Per-unit electricity (for shops that make goods): a product category and a charge for every 1 unit sold. The unit is a category, so a product's own category decides which rate applies.
- A month with no sheet uses the latest earlier month, so changing the rent in December never changes November. Saving writes only that month.
- Purchase price is not entered here: it comes from each product and is already inside the profit.
- Amounts are whole paise, 0 to 1,00,00,000 rupees. Names are 1 to 40 letters and unique. Every save is audited with the before and after.
- A plan feature (key `expenses`): when locked every call returns `403 FEATURE_LOCKED`.

Plug in: add `dsp_expenses.django_app` to INSTALLED_APPS, set `EXPENSES_AUDIT_SINK` and `EXPENSES_FEATURE_CHECK`, mount `path("api/expenses/", include("dsp_expenses.django_app.urls"))`, route `/api/expenses` needs `reports.view`.
