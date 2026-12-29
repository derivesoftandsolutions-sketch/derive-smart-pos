"""Who may call which route. First matching line wins; a route with no line is refused for everyone.

Every new endpoint needs a line here. The permission names are in modules/accounts (core/permissions.py).
"""
ROUTES = [
    # open to anyone (the page needs these before sign-in)
    ("/api/health", "GET", "@public"),
    ("/api/accounts/session", "GET", "@public"),
    ("/api/accounts/setup", "POST", "@public"),
    ("/api/accounts/login", "POST", "@public"),
    ("/api/accounts/request-access", "POST", "@public"),   # a new person asks to join; the owner approves
    ("/api/accounts/verify-email", "POST", "@public"),  # the owner types the code that was emailed
    ("/api/accounts/resend", "POST", "@public"),
    ("/api/accounts/forgot", "POST", "@public"),       # same answer whether or not the email exists
    ("/api/accounts/reset", "POST", "@public"),
    ("/api/accounts/dev-login", "POST", "@public"),  # answers only while developer mode is on
    # user management: admin only
    ("/api/accounts/users", "*", "users.manage"),
    ("/api/accounts/cashiers", "*", "users.manage"),
    ("/api/accounts/access-requests", "*", "users.manage"),
    # the signed-in person's own things: logout, change own password and email
    ("/api/accounts", "*", "@authenticated"),
    # counters (billing devices): the device side is open (a phone opening its link is not signed in yet); the owner's side needs counters.manage
    ("/api/messages", "*", "@authenticated"),  # chat: the module decides who may write to whom
    # messaging (WhatsApp / Telegram): billing staff see what is on and send a bill; setting up, offers, consent and help are the admin's
    ("/api/messaging/summary", "GET", "pos.use"),
    ("/api/messaging/send-invoice", "POST", "messaging.send"),
    ("/api/messaging", "*", "messaging.manage"),
    ("/api/counters/claim", "POST", "@public"),
    ("/api/counters/device", "GET", "@public"),
    ("/api/counters/heartbeat", "POST", "pos.use"),
    ("/api/counters/sign-off", "POST", "@authenticated"),
    ("/api/counters", "*", "counters.manage"),
    # catalog: everyone who bills may read; managers and admin edit; shop-wide catalog settings are admin only
    ("/api/catalog/settings", "GET", "catalog.view"),
    ("/api/catalog/settings", "*", "catalog.settings"),
    ("/api/catalog", "GET", "catalog.view"),
    ("/api/catalog", "*", "catalog.edit"),
    # masters: everyone reads; brands and units are edited by manager and admin; tax rates and currencies by the admin only
    ("/api/masters/taxes", "GET", "masters.view"),
    ("/api/masters/taxes", "*", "masters.settings"),
    ("/api/masters/currencies", "GET", "masters.view"),
    ("/api/masters/currencies", "*", "masters.settings"),
    ("/api/masters", "GET", "masters.view"),
    ("/api/masters", "*", "masters.edit"),
    # shop details: everyone who bills reads (the bill header); only the admin changes them
    ("/api/store", "GET", "pos.use"),
    ("/api/store", "*", "settings.manage"),
    # sales: everyone who bills makes and reads bills (a cashier sees only their own); cancelling needs bills.cancel; numbering is the admin's
    ("/api/sales/cancel", "POST", "bills.cancel"),
    ("/api/sales/settings", "GET", "pos.use"),
    ("/api/sales/settings", "*", "settings.manage"),
    ("/api/sales", "*", "pos.use"),
    # returns: finding a bill and reading credit notes is for everyone who bills; taking items back uses the same switch as cancelling a bill; the return window is the admin's
    ("/api/returns/settings", "GET", "pos.use"),
    ("/api/returns/settings", "*", "settings.manage"),
    ("/api/returns/returns", "POST", "bills.cancel"),
    ("/api/returns", "*", "pos.use"),
    # shifts (cash drawer): everyone who bills opens and closes their own shift; the return of other people's shifts is checked in the module (reports.view); the allowed difference is the admin's
    ("/api/shifts/settings", "GET", "pos.use"),
    ("/api/shifts/settings", "*", "settings.manage"),
    ("/api/shifts", "*", "pos.use"),
    # reports (the ledger): manager and admin; a person without reports.view would only ever see their own bills
    ("/api/reports", "*", "reports.view"),
    ("/api/expenses", "*", "reports.view"),
    # customers and udhaar: the cashier looks up, adds customers and takes payments; changing a customer or correcting an account is for the manager
    ("/api/customers/adjust", "POST", "customers.manage"),
    ("/api/customers", "PATCH", "customers.manage"),
    ("/api/customers", "*", "customers.use"),
    # offers and coupons: the billing screen previews them and reads the cashier limit; making and changing them is for the manager and admin
    # GST: the billing screen reads whether GST is on; the reports are for people who may see reports; switching it on is a setting
    ("/api/gst/settings", "GET", "pos.use"),
    ("/api/gst/settings", "*", "settings.manage"),
    # gift cards: the till sells a card and checks a code; the settings, the list, cancelling and correcting a card are for the manager and admin
    # the shop's own licence: everyone signed in may see it and read the developer's messages; the owner activates and syncs
    ("/api/licence/activate", "POST", "settings.manage"),
    ("/api/licence/sync", "POST", "settings.manage"),
    ("/api/licence", "*", "@authenticated"),
    # the developer console (only on the developer's own server): a shop's POS syncs with its activation key; everything else is for the developer
    ("/api/console/sync", "POST", "@public"),
    ("/api/console", "*", "console.manage"),
    # meetings: the admin runs them (host/...); a manager joins with a personal code
    ("/api/meetings/host", "*", "meetings.host"),
    ("/api/meetings", "*", "meetings.join"),
    ("/api/giftcards/settings", "GET", "pos.use"),
    ("/api/giftcards/lookup", "GET", "pos.use"),
    ("/api/giftcards/cards", "POST", "pos.use"),
    ("/api/giftcards", "*", "offers.manage"),
    # oil mill: the till may read the switches; batches and the rest are for manager and admin
    ("/api/oilmill/settings", "GET", "pos.use"),
    ("/api/oilmill/board", "GET", "pos.use"),     # the till shows today's oil rates
    ("/api/oilmill/loose/quote", "POST", "pos.use"),
    ("/api/oilmill", "*", "oilmill.manage"),
    ("/api/gst/ca/config", "*", "settings.manage"),            # the CA's address and the day are the owner's to set
    ("/api/gst", "*", "reports.view"),
    ("/api/scales/live", "POST", "@public"),                  # the helper program sends lines; the view checks its token
    ("/api/scales/helper-config", "GET", "@public"),          # the helper reads the port settings; token checked in the view
    ("/api/scales/live", "GET", "pos.use"),
    ("/api/scales/settings", "GET", "pos.use"),               # the billing screen reads how the shop weighs; changing it is for the manager and admin
    ("/api/scales", "*", "settings.manage"),
    ("/api/loyalty/settings", "GET", "pos.use"),             # the billing screen reads the rules; changing them is for the manager and admin
    ("/api/loyalty/settings", "*", "offers.manage"),
    ("/api/loyalty/customers", "GET", "customers.use"),
    ("/api/loyalty", "*", "offers.manage"),
    ("/api/offers/preview", "POST", "pos.use"),
    ("/api/offers/settings", "GET", "pos.use"),
    ("/api/offers/gift-images", "GET", "pos.use"),   # the gift picture on the billing screen
    ("/api/offers", "*", "offers.manage"),
    # purchases and suppliers: manager and admin
    ("/api/purchases", "*", "purchases.manage"),
    # printing: everyone who bills may print and open the drawer; the printer's set-up is for the manager and admin
    ("/api/printing/settings", "GET", "printing.view"),
    ("/api/printing/settings", "*", "printing.manage"),
    ("/api/printing/devices", "GET", "printing.manage"),
    ("/api/printing/test", "POST", "printing.manage"),
    ("/api/printing/cut-test", "POST", "printing.manage"),
    ("/api/printing/setup-script", "GET", "printing.manage"),
    ("/api/printing", "*", "printing.print"),
    # the audit log: admin only
    ("/api/audit", "GET", "audit.view"),
]
