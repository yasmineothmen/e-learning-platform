from django.contrib import admin
from django.urls import include, path

handler403 = "apps.core.views.error_403"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.courses.urls")),
    path("", include("apps.learning.urls")),
    path("", include("apps.assessments.urls")),
    path("", include("apps.communication.urls")),
    path("", include("apps.dashboard.urls")),
    path("", include("apps.reporting.urls")),
]
