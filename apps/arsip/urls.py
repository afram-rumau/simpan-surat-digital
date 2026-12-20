from django.urls import path

from apps.arsip.views import dashboard, kategori, log, pengaturan, sampah, surat, unggahan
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
    path("kategori/", kategori.kategori_daftar, name="kategori_daftar"),
    path("kategori/tambah/", kategori.kategori_tambah, name="kategori_tambah"),
    path("kategori/<int:pk>/ubah/", kategori.kategori_ubah, name="kategori_ubah"),
    path("kategori/<int:pk>/hapus/", kategori.kategori_hapus, name="kategori_hapus"),
    path("log/", log.log, name="log"),
    path("pengaturan/", pengaturan.pengaturan, name="pengaturan"),
]
