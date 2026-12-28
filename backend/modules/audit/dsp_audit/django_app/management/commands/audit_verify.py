from django.core.management.base import BaseCommand, CommandError

from ... import service


class Command(BaseCommand):
    help = "Check that no audit entry was changed, removed or inserted."

    def handle(self, *args, **options):
        result = service.verify_all()
        if not result.ok:
            raise CommandError(f"AUDIT LOG DAMAGED at entry {result.bad_seq}: {result.reason}. "
                               f"{result.checked} entries before it are fine.")
        self.stdout.write(f"OK: {result.checked} entries, chain intact. Newest hash: {result.head_hash}")
