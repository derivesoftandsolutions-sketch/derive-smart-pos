from django.urls import include, path

urlpatterns = [path("api/catalog/", include("dsp_catalog.django_app.urls"))]
