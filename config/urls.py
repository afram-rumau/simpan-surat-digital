from django.urls import include, path

from apps.core.views import healthz

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("", include("apps.accounts.urls")),
    path("", include("apps.arsip.urls")),
]

handler403 = "apps.core.views.galat_403"
handler404 = "apps.core.views.galat_404"
handler500 = "apps.core.views.galat_500"
