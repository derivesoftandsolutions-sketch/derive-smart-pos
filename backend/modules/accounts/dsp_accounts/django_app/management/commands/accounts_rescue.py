"""Locked out? Run this on the computer where the backend runs (it needs no sign-in, so it is only for the person who owns that computer).

  python manage.py accounts_rescue                       list everyone, with what is wrong (switched off, locked, waiting)
  python manage.py accounts_rescue --email a@b.com --password "New pass 123"     set a new password, switch the account on, unlock it
  python manage.py accounts_rescue --email a@b.com       switch the account on and unlock it (password unchanged)
"""
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from dsp_accounts.core import check_password
from dsp_accounts.django_app import conf, service
from dsp_accounts.django_app.models import User


class Command(BaseCommand):
    help = "List the accounts, or switch one on, unlock it and optionally set a new password."

    def add_arguments(self, parser):
        parser.add_argument("--email")
        parser.add_argument("--password")

    def handle(self, *args, **opts):
        if not opts["email"]:
            self.stdout.write(f"Developer mode is {'ON' if conf.developer_mode() else 'OFF (set DSP_DEVELOPER_MODE=1 in backend/.env and restart to see the developer button)'}.")
            rows = User.objects.order_by("role", "email")
            if not rows:
                self.stdout.write("No accounts yet: open the web page and create the owner account.")
            for u in rows:
                notes = [n for n, bad in (("SWITCHED OFF", not u.is_active), ("LOCKED", bool(u.locked_until and u.locked_until > timezone.now())),
                                          ("email not verified", not u.email_verified), ("waiting for approval", u.access_requested)) if bad]
                self.stdout.write(f"  {u.role:<10} {u.email}  {', '.join(notes) or 'ok'}")
            return
        email = service.normalize_email(opts["email"])
        user = User.objects.filter(email=email).first()
        if user is None:
            raise CommandError(f"No account with the email {email}. Run without options to see who exists.")
        if opts["password"]:
            problem = check_password(opts["password"])
            if problem:
                raise CommandError(problem)
            user.password_hash = make_password(opts["password"])
        user.is_active, user.email_verified, user.access_requested = True, True, False
        user.failed_attempts, user.locked_until = 0, None
        user.save()
        self.stdout.write(f"{email} is switched on and unlocked" + (", with the new password." if opts["password"] else "."))
