from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import User


class RescueTests(TestCase):
    def test_switch_on_unlock_and_new_password(self):
        owner = service.create_owner("own@shop.in", "Owner", "Old pass 12345")
        User.objects.filter(pk=owner.pk).update(is_active=False, failed_attempts=9, locked_until=timezone.now() + timedelta(hours=1))
        out = StringIO()
        call_command("accounts_rescue", stdout=out)
        self.assertIn("SWITCHED OFF", out.getvalue())
        call_command("accounts_rescue", email="OWN@shop.in", password="New pass 12345", stdout=StringIO())
        user, _ = service.login("own@shop.in", "New pass 12345")
        self.assertTrue(user.is_active)

    def test_bad_input(self):
        with self.assertRaises(CommandError):
            call_command("accounts_rescue", email="nobody@x.in", stdout=StringIO())
        service.create_owner("own@shop.in", "Owner", "Old pass 12345")
        with self.assertRaises(CommandError):
            call_command("accounts_rescue", email="own@shop.in", password="abc", stdout=StringIO())
