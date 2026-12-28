"""Development helper: make the developer account that can use the "Sign in as a developer" door.

Works only while developer mode is on (set DSP_DEVELOPER_MODE=1). A shop never has this account.
"""
from django.core.management.base import BaseCommand, CommandError

from dsp_accounts.django_app import service
from dsp_accounts.django_app.service import AccountsError


class Command(BaseCommand):
    help = "Create the developer account (default email 'developer@dev.test', password 'Developer pass 1')."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="developer@dev.test")
        parser.add_argument("--password", default="Developer pass 1")
        parser.add_argument("--name", default="Developer")

    def handle(self, *args, **opts):
        try:
            user = service.create_developer(opts["email"], opts["name"], opts["password"])
        except AccountsError as exc:
            if exc.code == "EMAIL_TAKEN":
                self.stdout.write(f"'{service.normalize_email(opts['email'])}' already exists. Nothing changed.")
                return
            raise CommandError(exc.message) from None
        self.stdout.write(f"Developer account ready: {user.email}")
