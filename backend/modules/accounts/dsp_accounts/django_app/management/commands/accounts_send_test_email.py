"""python manage.py accounts_send_test_email you@gmail.com : checks that the email settings (.env) really send."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ....core import check_email, normalize_email
from ... import verification


class Command(BaseCommand):
    help = "Send one test email to check the EMAIL_* settings."

    def add_arguments(self, parser):
        parser.add_argument("to")

    def handle(self, *args, **options):
        to = normalize_email(options["to"])
        if message := check_email(to):
            raise CommandError(message)
        if "console" in settings.EMAIL_BACKEND:
            self.stdout.write("Email is in console mode (no EMAIL_HOST_USER / EMAIL_HOST_PASSWORD in .env): the message is printed here, nothing is sent.")
        if verification.send("test", to, f"{verification.conf.brand()} email test", ["This is a test. Your email settings work."]):
            self.stdout.write(f"Sent to {to}.")
            return
        from ...models import EmailLog
        error = EmailLog.objects.filter(kind="test", ok=False).first()
        hint = ("Use the 16-character App Password (Google account > Security > 2-Step Verification > App passwords), not the normal password."
                if error and error.error == "SMTPAuthenticationError" else "Check EMAIL_HOST, EMAIL_PORT and your internet connection.")
        raise CommandError(f"Could not send ({error.error if error else 'unknown'}). {hint}")
