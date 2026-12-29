from django.urls import re_path

from . import views, views_board as vb, views_job as vj, views_pack as vp

# mount at api/oilmill/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^materials/?$", vp.materials),
    re_path(r"^materials/alerts/?$", vp.alerts),
    re_path(r"^materials/(?P<pk>[0-9a-fA-F-]+)/receive/?$", vp.material_receive),
    re_path(r"^materials/(?P<pk>[0-9a-fA-F-]+)/adjust/?$", vp.material_adjust),
    re_path(r"^materials/(?P<pk>[0-9a-fA-F-]+)/moves/?$", vp.material_moves),
    re_path(r"^materials/(?P<pk>[0-9a-fA-F-]+)/?$", vp.material),
    re_path(r"^variants/?$", vp.variants),
    re_path(r"^variants/(?P<pk>[0-9a-fA-F-]+)/?$", vp.variant),
    re_path(r"^fills/?$", vp.fills),
    re_path(r"^fills/(?P<pk>[0-9a-fA-F-]+)/cancel/?$", vp.fill_cancel),
    re_path(r"^rates/?$", vj.rates),
    re_path(r"^rates/(?P<pk>[0-9a-fA-F-]+)/?$", vj.rate),
    re_path(r"^jobs/?$", vj.jobs),
    re_path(r"^jobs/(?P<pk>[0-9a-fA-F-]+)/press/?$", vj.job_press),
    re_path(r"^jobs/(?P<pk>[0-9a-fA-F-]+)/deliver/?$", vj.job_deliver),
    re_path(r"^jobs/(?P<pk>[0-9a-fA-F-]+)/cancel/?$", vj.job_cancel),
    re_path(r"^board/?$", vb.board),
    re_path(r"^board/(?P<pk>[0-9a-fA-F-]+)/history/?$", vb.board_history),
    re_path(r"^loose/quote/?$", vb.loose_quote),
    re_path(r"^report/?$", vb.report),
    re_path(r"^batches/?$", views.batches_view),
    re_path(r"^batches/(?P<pk>[0-9a-fA-F-]+)/cancel/?$", views.cancel_view),
    re_path(r"^batches/(?P<pk>[0-9a-fA-F-]+)/?$", views.batch_view),
]
