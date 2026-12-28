from django.urls import include, path

urlpatterns = [path("api/counters/", include("dsp_counters.django_app.urls")), path("api/accounts/", include("dsp_accounts.django_app.urls"))]
