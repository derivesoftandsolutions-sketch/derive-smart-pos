from django.apps import AppConfig
from django.conf import settings
from django.db.models.signals import post_migrate


def _make_developer(sender, **kwargs):
    """Development only: after `migrate`, make the developer account so "Sign in as a developer" works at once."""
    if not settings.ACCOUNTS_DEVELOPER_MODE or sender.label != "accounts":
        return
    from dsp_accounts.django_app import service
    from dsp_accounts.django_app.service import AccountsError
    try:
        service.create_developer("developer@dev.test", "Developer", "Developer pass 1")
    except AccountsError:
        pass  # already there


class StatusConfig(AppConfig):
    name = "apps.status"
    label = "status"

    def ready(self):
        post_migrate.connect(_make_developer)
