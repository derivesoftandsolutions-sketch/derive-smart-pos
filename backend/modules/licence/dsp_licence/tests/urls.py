from django.urls import include, path

urlpatterns = [path("api/licence/", include("dsp_licence.django_app.urls"))]
