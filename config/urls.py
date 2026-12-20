from django.urls import include, path

from apps.core.views import healthz

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("", include("apps.accounts.urls")),
    path("", include("apps.arsip.urls")),
]
