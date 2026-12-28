from django.urls import re_path

from . import views

CH = r"(?P<name>whatsapp|telegram)"

# mount at api/messaging/. Route rules: summary and send-invoice need billing rights; everything else is the admin's (messaging.manage).
urlpatterns = [
    re_path(r"^summary/?$", views.summary),
    re_path(r"^send-invoice/?$", views.send_invoice),
    re_path(r"^$", views.overview),
    re_path(rf"^channels/{CH}/?$", views.channel),
    re_path(rf"^channels/{CH}/check/?$", views.check),
    re_path(rf"^channels/{CH}/pause/?$", views.pause),
    re_path(r"^telegram/poll/?$", views.poll),
    re_path(r"^telegram/link-code/?$", views.link_code),
    re_path(r"^contacts/?$", views.contact_list),
    re_path(r"^send-offer/?$", views.send_offer),
    re_path(r"^dues/?$", views.dues),
    re_path(r"^send-reminders/?$", views.send_reminders),
    re_path(r"^log/?$", views.log),
    re_path(r"^tickets/?$", views.tickets),
]
