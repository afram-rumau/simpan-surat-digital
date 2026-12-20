from django.urls import include, path

from apps.core.views import branding_logo, healthz

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("branding/<str:jenis>/", branding_logo, name="branding_logo"),
    path("", include("apps.accounts.urls")),
    path("", include("apps.arsip.urls")),
]

handler403 = "apps.core.views.galat_403"
handler404 = "apps.core.views.galat_404"
handler500 = "apps.core.views.galat_500"
