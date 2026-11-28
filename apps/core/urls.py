from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("manage/settings/", views.platform_settings, name="settings"),
    path("media/<path:path>", views.public_media, name="public_media"),
]
