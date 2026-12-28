from django.urls import re_path

from . import code_views, views

ID = r"(?P<user_id>[0-9a-fA-F-]{36})"

# mount at api/accounts/ (before any catch-all route). The host needs AccountsMiddleware and route rules (README).
urlpatterns = [
    re_path(r"^session/?$", views.session),
    re_path(r"^setup/?$", views.setup),
    re_path(r"^login/?$", views.login),
    re_path(r"^request-access/?$", code_views.request_access),
    re_path(r"^verify-email/?$", code_views.verify_email),
    re_path(r"^resend/?$", code_views.resend),
    re_path(r"^forgot/?$", code_views.forgot),
    re_path(r"^reset/?$", code_views.reset),
    re_path(r"^dev-login/?$", views.dev_login),
    re_path(r"^logout/?$", views.logout),
    re_path(r"^password/?$", views.password),
    re_path(r"^email/?$", views.email),
    re_path(r"^users/?$", views.users),
    re_path(r"^cashiers/?$", views.cashiers),
    re_path(r"^access-requests/?$", code_views.access_requests),
    re_path(rf"^access-requests/{ID}/?$", code_views.access_decision),
    re_path(rf"^users/{ID}/?$", views.user_detail),
    re_path(rf"^users/{ID}/reset/?$", views.user_reset),
    re_path(rf"^users/{ID}/unlock/?$", views.user_unlock),
]
