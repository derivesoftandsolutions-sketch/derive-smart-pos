from django.urls import include, path

urlpatterns = [path("api/oilmill/", include("dsp_oilmill.django_app.urls"))]
