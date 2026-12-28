from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]+"
# mount at api/console/ on the developer's own server only. sync/ is for the shops' POS (it checks the activation key itself); the rest needs console.manage.
urlpatterns = [
    re_path(r"^sync/?$", views.sync),
    re_path(r"^mode/?$", views.mode),
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^stats/?$", views.stats),
    re_path(r"^plans/?$", views.plans),
    re_path(r"^plans/(?P<pk>[0-9]+)/?$", views.plan),
    re_path(r"^shops/?$", views.shops),
    re_path(rf"^shops/(?P<pk>{ID})/?$", views.shop),
    re_path(rf"^shops/(?P<pk>{ID})/subscribe/?$", views.subscribe),
    re_path(rf"^shops/(?P<pk>{ID})/payment/?$", views.payment),
    re_path(rf"^shops/(?P<pk>{ID})/suspend/?$", views.suspend),
    re_path(rf"^shops/(?P<pk>{ID})/resume/?$", views.resume),
    re_path(rf"^shops/(?P<pk>{ID})/unbind/?$", views.unbind),
    re_path(rf"^shops/(?P<pk>{ID})/suggest/?$", views.suggest),
    re_path(rf"^shops/(?P<pk>{ID})/subscriptions/(?P<sub_id>[0-9]+)/cancel/?$", views.cancel_sub),
    re_path(r"^notices/?$", views.notices),
    re_path(r"^notices/(?P<pk>[0-9]+)/end/?$", views.notice_end),
]
