from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]+"
# mount at api/meetings/. host/... is for the person who runs meetings; the rest is for anyone invited. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^host/settings/?$", views.host_settings),
    re_path(r"^host/people/?$", views.host_people),
    re_path(r"^host/meetings/?$", views.host_meetings),
    re_path(rf"^host/meetings/(?P<pk>{ID})/?$", views.host_meeting),
    re_path(rf"^host/meetings/(?P<pk>{ID})/end/?$", views.host_end),
    re_path(rf"^host/meetings/(?P<pk>{ID})/invites/?$", views.host_invite),
    re_path(rf"^host/meetings/(?P<pk>{ID})/invites/(?P<invite_id>[0-9]+)/revoke/?$", views.host_revoke),
    re_path(r"^mine/?$", views.mine),
    re_path(r"^join/?$", views.join),
    re_path(rf"^room/(?P<pk>{ID})/enter/?$", views.enter),
    re_path(rf"^room/(?P<pk>{ID})/poll/?$", views.poll),
    re_path(rf"^room/(?P<pk>{ID})/signal/?$", views.signal),
    re_path(rf"^room/(?P<pk>{ID})/chat/?$", views.chat),
]
