# customers

Customers and their udhaar (credit) account. A customer has a name, an optional mobile number (10 digits, unique), an optional address and an optional credit limit (0 = no limit).

- The account is a list of entries that are never edited or deleted: `sale` (+, an udhaar bill), `sale_cancel` (-, the bill was cancelled), `payment` (-, money received, with cash/UPI/card), `adjust` (+ or -, a manager's correction or write-off with a written reason).
- `balance_paise` on the customer is kept equal to the sum of the entries; only `service.post_entry` changes it, under a row lock. Positive = the customer owes; negative = paid in advance.
- The `sales` module calls `check_can_owe` (locks the customer and refuses a bill that would pass the credit limit, or a hidden customer) and `post_entry` inside the bill's own transaction, so a bill and its udhaar entry are saved together or not at all. Cancelling a bill posts the matching `sale_cancel`.
- Customers are hidden, never deleted. Hidden customers cannot buy on udhaar.
- Plan feature `customers`: when locked every call returns `403 FEATURE_LOCKED` and udhaar bills are refused.
- Permissions: `customers.use` (cashier and manager): find, add, take payments. `customers.manage` (manager and admin): change details and limit, hide, correct an account.

Plug in: add `dsp_customers.django_app` to INSTALLED_APPS, set `CUSTOMERS_AUDIT_SINK` and `CUSTOMERS_FEATURE_CHECK`, mount `path("api/customers/", include("dsp_customers.django_app.urls"))`, add the route lines from `config/auth_rules.py`, add the two permissions to `ACCOUNTS_ROLE_PERMISSIONS`.

## Email
A customer may have an email (optional, lower-cased, checked). The customer search (`q`) matches name, mobile or email.
