from django.urls import path

from apps.arsip.views import surat
from apps.arsip.views.beranda import beranda

app_name = "arsip"

urlpatterns = [
    path("", beranda, name="beranda"),
    path("surat/", surat.daftar, name="daftar"),
]
