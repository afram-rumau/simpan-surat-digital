from django.urls import path

from apps.arsip.views.beranda import beranda

app_name = "arsip"

urlpatterns = [
    path("", beranda, name="beranda"),
]
