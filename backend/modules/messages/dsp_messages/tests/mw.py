"""Test helper: who is calling, taken from the X-Test-User header (the real guard is the accounts middleware)."""
from dsp_accounts.django_app.models import User


class TestUser:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        uid = request.META.get("HTTP_X_TEST_USER", "")
        request.dsp_user = User.objects.filter(pk=uid).first() if uid else None
        return self.get_response(request)
