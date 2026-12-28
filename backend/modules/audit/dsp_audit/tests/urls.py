from django.urls import include, path

urlpatterns = [path("api/audit/", include("dsp_audit.django_app.urls"))]
