from django.urls import include, path

urlpatterns = [path("api/meetings/", include("dsp_meetings.django_app.urls")), path("api/messages/", include("dsp_messages.django_app.urls"))]
