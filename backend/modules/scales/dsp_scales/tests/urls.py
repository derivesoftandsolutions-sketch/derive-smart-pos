from django.urls import include, path

urlpatterns = [path("api/scales/", include("dsp_scales.django_app.urls"))]
