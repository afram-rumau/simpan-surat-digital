from django.urls import path

from apps.arsip.views import dashboard, sampah, surat, unggahan
from apps.arsip.views.beranda import beranda

app_name = "arsip"

urlpatterns = [
    path("", beranda, name="beranda"),
    path("dashboard/", dashboard.dashboard, name="dashboard"),
    path("surat/", surat.daftar, name="daftar"),
    path("surat/tambah/", surat.tambah, name="tambah"),
    path("surat/<int:pk>/", surat.detail, name="detail"),
    path("surat/<int:pk>/ubah/", surat.ubah, name="ubah"),
    path("surat/<int:pk>/hapus/", surat.hapus, name="hapus"),
    path("lampiran/<int:pk>/unduh/", surat.unduh, name="unduh"),
    path("lampiran/<int:pk>/pratinjau/", surat.pratinjau, name="pratinjau"),
    path("lampiran/<int:pk>/hapus/", surat.hapus_lampiran, name="hapus_lampiran"),
    path("sampah/", sampah.sampah, name="sampah"),
    path("sampah/<int:pk>/pulihkan/", sampah.pulihkan, name="pulihkan"),
    path("unggahan/mulai/", unggahan.mulai, name="unggahan_mulai"),
    path("unggahan/<uuid:pk>/potongan/", unggahan.potongan, name="unggahan_potongan"),
    path("unggahan/<uuid:pk>/selesai/", unggahan.selesai, name="unggahan_selesai"),
    path("unggahan/<uuid:pk>/status/", unggahan.status, name="unggahan_status"),
    path("unggahan/<uuid:pk>/batal/", unggahan.batal, name="unggahan_batal"),
]
