"""derive-pos backend settings. Development defaults; every switch can be set with an environment variable."""
import os
import secrets
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
from config.envfile import load as _load_env  # noqa: E402  (before anything reads the environment)

if _load_env(BASE_DIR / ".env", create=not TESTING):
    print("Created backend/.env (email settings). Open it to add your Gmail App Password.")

# Plug-and-play modules: each modules/<name>/ folder holds one importable package (dsp_<name>) with README, API and CHANGELOG.
for _module in sorted((BASE_DIR / "modules").glob("*")):
    if _module.is_dir() and str(_module) not in sys.path:
        sys.path.append(str(_module))

DATA_DIR = Path(os.environ.get("DSP_DATA_DIR") or BASE_DIR / "data").expanduser().resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _secret_key() -> str:
    path = DATA_DIR / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(64), encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text(encoding="utf-8").strip()


def _flag(name: str, default: str) -> bool:
    return os.environ.get(name, default) == "1"


SECRET_KEY = _secret_key()
DEBUG = _flag("DSP_DEBUG", "1")
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "apps.status",
    "dsp_audit.django_app",
    "dsp_accounts.django_app",
    "dsp_catalog.django_app",
    "dsp_masters.django_app",
    "dsp_store.django_app",
    "dsp_sales.django_app",
    "dsp_returns.django_app",
    "dsp_shifts.django_app",
    "dsp_loyalty.django_app",
    "dsp_scales.django_app",
    "dsp_gst.django_app",
    "dsp_giftcards.django_app",
    "dsp_oilmill.django_app",
    "dsp_meetings.django_app",
    "dsp_licence.django_app",
    "dsp_printing.django_app",
    "dsp_reports.django_app",
    "dsp_expenses.django_app",
    "dsp_customers.django_app",
    "dsp_purchases.django_app",
    "dsp_offers.django_app",
    "dsp_counters.django_app",
    "dsp_messages.django_app",
    "dsp_messaging.django_app",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "dsp_accounts.django_app.middleware.AccountsMiddleware",  # sign-in and permission guard for every /api/ call
]
# The licence: where the developer's server is, and the public key that proves a licence is his. Both come from the environment (or are set in the release).
LICENCE_CONTROL_URL = os.environ.get("DSP_CONTROL_URL", "")
LICENCE_PUBLIC_KEY = os.environ.get("DSP_LICENCE_PUBKEY", "")
LICENCE_REQUIRED = _flag("DSP_LICENCE_REQUIRED", "0")        # 1: paid features stay locked without a valid licence
LICENCE_VERSION = "1.0"
LICENCE_STATS = "config.licence_glue"
LICENCE_AUDIT_SINK = "dsp_audit.django_app.sink.record"
# The developer's own server (DSP_MODE=control) also runs the console: shops, plans, payments, messages and licences for every shop. A shop's install never has it.
CONTROL_MODE = os.environ.get("DSP_MODE", "") == "control"
if CONTROL_MODE or TESTING:
    INSTALLED_APPS.append("dsp_console.django_app")
CONSOLE_AUDIT_SINK = "dsp_audit.django_app.sink.record"
CONSOLE_KEY_FILE = str(DATA_DIR / "licence-signing.key")
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(DATA_DIR / "db.sqlite3"),
        "OPTIONS": {
            # Several cashiers write at once: write-ahead mode lets readers work during a write, IMMEDIATE takes the write
            # lock at the start of a transaction, and the timeout makes a second writer wait instead of failing.
            "timeout": 20,
            "transaction_mode": "IMMEDIATE",
            "init_command": "PRAGMA journal_mode=WAL;",
        },
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = os.environ.get("DSP_TIME_ZONE", "Asia/Kolkata")  # "today" and bill dates follow the shop, not UTC
LANGUAGE_CODE = "en-us"
APP_VERSION = "0.1.0"

# ---- accounts module settings (ACCOUNTS_* namespace) ----
from .auth_rules import ROUTES as _ROUTES  # noqa: E402

ACCOUNTS_ROUTES = _ROUTES
# Module tests switch the guard on themselves where they test it; other tests call the endpoints directly.
ACCOUNTS_ENFORCE = False if TESTING else os.environ.get("DSP_ACCOUNTS_ENFORCE", "1") != "0"
ACCOUNTS_DEVELOPER_MODE = _flag("DSP_DEVELOPER_MODE", "0" if TESTING else "1")  # the sign-in page offers "Sign in as a developer"
ACCOUNTS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
ACCOUNTS_VERIFY_OWNER_EMAIL = True        # the owner proves the email with a 6-digit code before the account works
ACCOUNTS_BRAND = "config.shop.brand_name"  # the app name in the emails: derive-pos

# ---- email (the .env file): real Gmail when the two values are filled in, otherwise printed in the terminal ----
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "").replace(" ", "")   # Google shows App Passwords in groups of four
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND") or ("django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD
                                                    else "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL") or (f"{os.environ.get('DSP_EMAIL_BRAND') or 'derive-pos'} <{EMAIL_HOST_USER}>" if EMAIL_HOST_USER else "derive-pos <no-reply@localhost>")

# ---- catalog module settings (CATALOG_* namespace) ----
CATALOG_AUDIT_SINK = "dsp_audit.django_app.sink.record"
CATALOG_SHARED_PREFIX = "config.shop.code_prefix"  # the shop code from Store Settings starts every item code
CATALOG_MEDIA_ROOT = os.environ.get("DSP_MEDIA_ROOT") or str(DATA_DIR / "media")  # product pictures

# ---- store module settings (STORE_* namespace) ----
STORE_AUDIT_SINK = "dsp_audit.django_app.sink.record"
STORE_FEATURE_CHECK = "config.features.allowed"  # the plan decides which billing-screen options exist

# ---- loyalty module settings (LOYALTY_* namespace) ----
LOYALTY_AUDIT_SINK = "dsp_audit.django_app.sink.record"
LOYALTY_FEATURE_CHECK = "config.features.allowed"

# ---- sales module settings (SALES_* namespace) ----
SALES_AUDIT_SINK = "dsp_audit.django_app.sink.record"
SALES_SHARED_PREFIX = "config.shop.code_prefix"  # ... and every bill number
SALES_BILLING_GATE = "config.gates.billing_gate"     # may stop a bill: no open cash shift while the shop requires one
MEETINGS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
MEETINGS_FEATURE_CHECK = "config.features.allowed"
MEETINGS_PEOPLE = "config.meetings_glue"                # who can be invited, and where their invitation message goes
MEETINGS_NOTIFY = "config.meetings_glue"
MEETINGS_STUN = ["stun:stun.l.google.com:19302"]
MEETINGS_TURN = {"urls": [u for u in os.environ.get("DSP_TURN_URLS", "").split(",") if u], "username": os.environ.get("DSP_TURN_USER", ""), "credential": os.environ.get("DSP_TURN_PASS", "")}   # optional relay for strict networks
GIFTCARDS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
GIFTCARDS_FEATURE_CHECK = "config.features.allowed"
SALES_GIFTCARDS = "config.giftcard_glue"             # a bill can be paid, in part or in full, with a gift card
RETURNS_GIFTCARDS = "config.giftcard_glue"           # goods returned from such a bill put the money back on the card
GST_AUDIT_SINK = "dsp_audit.django_app.sink.record"
GST_FEATURE_CHECK = "config.features.allowed"
GST_SOURCE = "config.gst_source"                      # bills, credit notes and the shop's details, as plain dictionaries
SCALES_AUDIT_SINK = "dsp_audit.django_app.sink.record"
SCALES_FEATURE_CHECK = "config.features.allowed"
SALES_LOYALTY = "config.loyalty_glue"
RETURNS_LOYALTY = "config.loyalty_glue"             # points used and earned on a bill, and taken back when it is cancelled
SALES_COUNTER = "config.gates.invoice_counter"     # which billing counter a bill was made on (for the by-counter report)
SALES_FEATURE_CHECK = "config.features.allowed"   # udhaar (credit bills) is a plan feature

# ---- shifts module settings (SHIFTS_* namespace) ----
SHIFTS_AUDIT_SINK = "dsp_audit.django_app.sink.record"

# ---- returns module settings (RETURNS_* namespace) ----
RETURNS_AUDIT_SINK = "dsp_audit.django_app.sink.record"

# ---- customers module settings (CUSTOMERS_* namespace) ----
CUSTOMERS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
CUSTOMERS_FEATURE_CHECK = "config.features.allowed"

# ---- offers module settings (OFFERS_* namespace) ----
OFFERS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
OFFERS_FEATURE_CHECK = "config.features.allowed"

# ---- counters module settings (COUNTERS_* namespace) ----
COUNTERS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
COUNTERS_FEATURE_CHECK = "config.features.allowed"
COUNTERS_MAX = int(os.environ.get("DSP_MAX_COUNTERS", "3"))   # until the licence says how many the plan allows
ACCOUNTS_LOGIN_DOMAIN = "config.shop.login_domain"             # cashier login ids end with this (sam0001@rs.com)
ACCOUNTS_LOGIN_GATE = "config.gates.login_gate"               # a cashier may be allowed to sign in only on a connected counter

# ---- messages module settings (MESSAGES_* namespace) ----
MESSAGES_PEOPLE = "config.gates.chat_people"   # who may write to whom

# ---- messaging module settings (MESSAGING_* namespace): WhatsApp and Telegram for the shop's own customers ----
MESSAGING_AUDIT_SINK = "dsp_audit.django_app.sink.record"
MESSAGING_FEATURE_CHECK = "config.features.allowed"   # the plan decides (feature key "messaging")
MESSAGING_INVOICE = "config.gates.messaging_invoice"
MESSAGING_CUSTOMERS = "config.gates.messaging_customers"
MESSAGING_SHOP = "config.gates.messaging_shop"
MESSAGING_DUES = "config.gates.messaging_dues"
MESSAGING_TRANSPORT = os.environ.get("DSP_MESSAGING_TRANSPORT", "")   # empty = the real internet; tests point it at a pretend one
MESSAGING_DEFAULT_COUNTRY = os.environ.get("DSP_DEFAULT_COUNTRY", "91")
MESSAGING_SUPPORT = {"email": os.environ.get("DSP_SUPPORT_EMAIL", "derivesoftandsolutions@gmail.com"), "phone": os.environ.get("DSP_SUPPORT_PHONE", ""),
                     "whatsapp": os.environ.get("DSP_SUPPORT_WHATSAPP", "")}   # how a shop reaches us from the Help screen (blank ones are hidden)

# ---- oil mill module settings (OILMILL_* namespace) ----
OILMILL_AUDIT_SINK = "dsp_audit.django_app.sink.record"
OILMILL_FEATURE_CHECK = "config.features.allowed"

# ---- purchases module settings (PURCHASES_* namespace) ----
PURCHASES_AUDIT_SINK = "dsp_audit.django_app.sink.record"
PURCHASES_FEATURE_CHECK = "config.features.allowed"

# ---- expenses module settings (EXPENSES_* namespace) ----
EXPENSES_AUDIT_SINK = "dsp_audit.django_app.sink.record"
EXPENSES_FEATURE_CHECK = "config.features.allowed"

# ---- reports module settings (REPORTS_* namespace) ----
REPORTS_FEATURE_CHECK = "config.features.allowed"  # the plan decides whether reports exist

# ---- printing module settings (PRINTING_* namespace) ----
PRINTING_AUDIT_SINK = "dsp_audit.django_app.sink.record"

# ---- masters module settings (MASTERS_* namespace) ----
MASTERS_AUDIT_SINK = "dsp_audit.django_app.sink.record"
# Every role may read the masters (a cashier needs units and tax rates); the manager may also write brands and units.
ACCOUNTS_ROLE_PERMISSIONS = {"cashier": ["masters.view", "customers.use", "messaging.send"], "manager": ["meetings.join", "masters.view", "masters.edit", "customers.use", "customers.manage", "purchases.manage", "oilmill.manage", "offers.manage", "counters.manage", "messaging.send"]}
