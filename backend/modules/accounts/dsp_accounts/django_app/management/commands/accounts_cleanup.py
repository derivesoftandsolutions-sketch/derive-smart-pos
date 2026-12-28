"""python manage.py accounts_cleanup : removes old email codes and email logs (run it now and then)."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from ...models import EmailCode, EmailLog


class Command(BaseCommand):
    help = "Delete email codes older than 1 day and email logs older than 90 days."

    def handle(self, *args, **options):
        now = timezone.now()
        codes = EmailCode.objects.filter(created_at__lt=now - timedelta(days=1)).delete()[0]
        logs = EmailLog.objects.filter(created_at__lt=now - timedelta(days=90)).delete()[0]
        self.stdout.write(f"Removed {codes} codes and {logs} email logs.")
