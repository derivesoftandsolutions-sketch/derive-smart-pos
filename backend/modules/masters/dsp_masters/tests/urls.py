from django.urls import include, path

urlpatterns = [path("api/masters/", include("dsp_masters.django_app.urls"))]
