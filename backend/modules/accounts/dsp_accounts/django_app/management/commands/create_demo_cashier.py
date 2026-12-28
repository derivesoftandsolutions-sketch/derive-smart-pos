"""Development helper: add a ready-to-use demo cashier (email + password + PIN).

Real cashiers are added by the admin on the People page. This command only saves typing while testing.
It needs the owner account to exist, never changes an existing user, and is safe to run twice.
"""
from django.core.management.base import BaseCommand, CommandError

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import User


class Command(BaseCommand):
    help = "Create a demo cashier for testing (default: email 'cashier1', password 'Counter pass 1', PIN 4826)."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="cashier1@shop.test")
        parser.add_argument("--password", default="Counter pass 1")
        parser.add_argument("--pin", default="4826")

    def handle(self, *args, **opts):
        owner = User.objects.filter(is_owner=True).first()
        if owner is None:
            raise CommandError("There is no owner yet. Open the app and create the owner account first.")
        name = service.normalize_email(opts["email"])
        if User.objects.filter(email=name).exists():
            self.stdout.write(f"'{name}' already exists. Nothing changed.")
            return
        try:
            user = service.create_user(owner, email=name, display_name="Demo Cashier", role="cashier",
                                       password=opts["password"], pin=opts["pin"])
        except service.AccountsError as err:
            raise CommandError(err.message if hasattr(err, "message") else str(err))
        User.objects.filter(pk=user.pk).update(must_change_password=False)  # demo: no forced change
        self.stdout.write(self.style.SUCCESS(
            f"Demo cashier ready. Email: {name}  Password: {opts['password']}  PIN: {opts['pin']}"))
