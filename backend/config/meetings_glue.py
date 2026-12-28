"""The meetings module's two bridges to the rest of the shop. It imports neither accounts nor messages."""


def people() -> list[dict]:
    """Who the admin may invite: the shop's active managers."""
    from dsp_accounts.django_app.models import User
    return [{"id": u.id, "name": u.display_name, "email": u.email} for u in User.objects.filter(is_active=True, role="manager").order_by("display_name")]


def notify(actor, user_id, text: str) -> None:
    """Put the invitation, with that person's own join code, in their message window."""
    from dsp_messages.django_app import service
    service.send(actor, user_id, text)
