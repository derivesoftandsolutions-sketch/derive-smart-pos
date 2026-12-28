from django.urls import include, path

urlpatterns = [path("api/console/", include("dsp_console.django_app.urls"))]
