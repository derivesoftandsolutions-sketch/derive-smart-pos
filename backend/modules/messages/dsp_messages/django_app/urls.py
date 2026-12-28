from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/messages/. Every call needs a signed-in person (route rule "@authenticated"); the module itself decides who may write to whom.
urlpatterns = [
    re_path(r"^$", views.conversations),
    re_path(r"^unread/?$", views.unread),
    re_path(rf"^with/(?P<other_id>{ID})/?$", views.thread),
    re_path(rf"^(?P<message_id>{ID})/image/?$", views.image),
]
