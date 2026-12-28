"""The backend's .env file: made with safe defaults the first time the server starts, then read into the environment.
Values already set in the real environment win. Nothing here is a secret until you type one in; the file is never committed."""
import os
from pathlib import Path

TEMPLATE = """# derive-pos settings. This file was created automatically; edit it and restart the backend.
# Never share it and never commit it (it will hold your email password).

# ---- Email: sign-up code, forgot password ----------------------------------------------------
# With the two lines below empty, no real email is sent: the code is printed in the backend
# terminal and shown on the sign-up screen (development only).
# To send real email with Gmail:
#   1. Google account > Security > turn on 2-Step Verification
#   2. Google account > search "App passwords" > make one named derive-pos > copy the 16 letters
#   3. Put your Gmail address and that App Password below (spaces do not matter), restart the backend
#   4. Check it:  python manage.py accounts_send_test_email you@gmail.com
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
# Optional: how the sender appears. Gmail only allows your own address after the name.
# DEFAULT_FROM_EMAIL=ROOT & SEED PRODUCTS <you@gmail.com>
# Other mail services: also set EMAIL_HOST, EMAIL_PORT (587) and EMAIL_USE_TLS (1)
"""


def load(path: Path, create: bool = True) -> bool:
    """Make `path` with the template when missing (create=True), then put its KEY=VALUE lines into os.environ. True when it was just made."""
    made = False
    if create and not path.exists():
        try:
            path.write_text(TEMPLATE, encoding="utf-8")
            try:
                path.chmod(0o600)
            except OSError:
                pass
            made = True
        except OSError:
            return False
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return made
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key.strip() and value != "":
            os.environ.setdefault(key.strip(), value)
    return made
