from django.urls import path

from apps.arsip.views import sampah, surat
from apps.arsip.views.beranda import beranda

app_name = "arsip"

urlpatterns = [
    path("", beranda, name="beranda"),
    path("surat/", surat.daftar, name="daftar"),
    path("surat/<int:pk>/", surat.detail, name="detail"),
    path("surat/<int:pk>/hapus/", surat.hapus, name="hapus"),
    path("lampiran/<int:pk>/unduh/", surat.unduh, name="unduh"),
    path("lampiran/<int:pk>/pratinjau/", surat.pratinjau, name="pratinjau"),
    path("sampah/", sampah.sampah, name="sampah"),
    path("sampah/<int:pk>/pulihkan/", sampah.pulihkan, name="pulihkan"),
]
