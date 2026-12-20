import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError

from apps.core.models import Pengaturan

pytestmark = pytest.mark.django_db


def test_pengaturan_singleton_dan_cache(django_assert_num_queries):
    awal = Pengaturan.load()
    assert awal.pk == 1
    assert "Simpan Surat Digital" in awal.nama_aplikasi
    assert awal.warna_primary == "#0E2841"
    assert awal.warna_accent == "#FFD100"
    assert awal.warna_surface == "#FFFFFF"

    cache.clear()
    with django_assert_num_queries(1):
        a = Pengaturan.load()
    with django_assert_num_queries(0):
        b = Pengaturan.load()
    assert a.pk == b.pk == 1

    a.nama_aplikasi = "Arsip Baru"
    a.save()
    with django_assert_num_queries(1):
        assert Pengaturan.load().nama_aplikasi == "Arsip Baru"


def test_pengaturan_paksa_pk_satu():
    lain = Pengaturan(pk=99, nama_aplikasi="Lain")
    lain.save()
    assert Pengaturan.objects.count() == 1
    assert Pengaturan.objects.get().pk == 1


def test_pengaturan_warna_validasi():
    p = Pengaturan.load()
    p.warna_primary = "biru"
    with pytest.raises(ValidationError):
        p.full_clean()
    p.warna_primary = "#0E2841"
    p.warna_accent = "#FFD100"
    p.warna_surface = "#FFFFFF"
    p.full_clean()


def test_rgb_properti():
    p = Pengaturan(warna_primary="#0E2841", warna_accent="#FFD100", warna_surface="#FFFFFF")
    assert p.primary_rgb == "14 40 65"
    assert p.accent_rgb == "255 209 0"
    assert p.surface_rgb == "255 255 255"


def test_google_siap_butuh_env_dan_toggle(settings):
    p = Pengaturan.load()
    settings.GOOGLE_CLIENT_ID = ""
    settings.GOOGLE_CLIENT_SECRET = ""
    assert p.google_siap is False

    settings.GOOGLE_CLIENT_ID = "id-google"
    settings.GOOGLE_CLIENT_SECRET = "rahasia-google"
    assert p.google_siap is False  # toggle masih nonaktif

    p.google_login_aktif = True
    assert p.google_siap is True

    settings.GOOGLE_CLIENT_SECRET = ""
    assert p.google_siap is False
