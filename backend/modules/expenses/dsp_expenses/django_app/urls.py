from django.urls import re_path

from . import views

# mount at api/expenses/. The host's route rules decide who may call (reports.view).
urlpatterns = [re_path(r"^$", views.sheet)]
