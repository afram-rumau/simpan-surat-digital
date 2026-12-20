from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

import pytest
from django.db import connection

from apps.arsip.models import ActivityLog, JenisAktivitas
from apps.arsip.services.log import catat_aktivitas

pytestmark = pytest.mark.django_db

WIT = ZoneInfo("Asia/Jayapura")


def ubah_waktu(log, waktu_wit: datetime):
    """Ubah waktu log lewat SQL mentah (model append-only tidak mengizinkan update)."""
    with connection.cursor() as kursor:
        kursor.execute(
            "UPDATE arsip_activitylog SET waktu = %s WHERE id = %s",
            [waktu_wit.astimezone(dt_timezone.utc).replace(tzinfo=None), log.pk],
        )
    log.refresh_from_db()
    return log


def test_log_hanya_admin(client, petugas_user, pimpinan_user, pengguna_user):
    for user in (petugas_user, pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.get("/log/").status_code == 403


def test_log_menampilkan_kolom_dan_data(client, admin_user):
    catat_aktivitas(
        admin_user,
        JenisAktivitas.UNGGAH_LAMPIRAN,
        objek_tipe="lampiran",
        objek_id="12",
        objek_label="114/LLDIKTI14/2026",
        ringkasan="12,4 MB PDF • Status: Bersih",
        ip="10.0.0.9",
    )
    client.force_login(admin_user)
    isi = client.get("/log/").content.decode()
    for teks in [
        "Log Aktivitas",
        "Read-Only",
        "Dr. Markus Wenda",
        "UNGGAH_LAMPIRAN",
        "114/LLDIKTI14/2026",
        "12,4 MB PDF",
    ]:
        assert teks in isi


def test_filter_jenis_pengguna_tanggal_dan_cari(client, admin_user, petugas_user):
    log_a = catat_aktivitas(
        admin_user, JenisAktivitas.UNDUH_BERKAS, objek_label="A/1", ringkasan="Unduh berkas A"
    )
    log_b = catat_aktivitas(
        petugas_user, JenisAktivitas.TAMBAH_SURAT, objek_label="B/2", ringkasan="Buat surat B"
    )
    client.force_login(admin_user)

    isi = client.get("/log/", {"jenis": "UNDUH_BERKAS"}).content.decode()
    assert "A/1" in isi and "B/2" not in isi

    isi = client.get("/log/", {"pengguna": petugas_user.pk}).content.decode()
    assert "B/2" in isi and "A/1" not in isi

    isi = client.get("/log/", {"q": "Buat surat"}).content.decode()
    assert "B/2" in isi and "A/1" not in isi

    isi = client.get("/log/", {"jenis": "tidak-ada"}).content.decode()
    assert "A/1" in isi and "B/2" in isi  # jenis tidak valid diabaikan


def test_filter_tanggal_memakai_batas_hari_wit(client, admin_user):
    log_late = catat_aktivitas(admin_user, JenisAktivitas.LOGIN_SUKSES, objek_label="LATE/20")
    ubah_waktu(log_late, datetime(2026, 12, 20, 23, 30, tzinfo=WIT))
    log_early = catat_aktivitas(admin_user, JenisAktivitas.LOGIN_SUKSES, objek_label="EARLY/21")
    ubah_waktu(log_early, datetime(2026, 12, 21, 0, 30, tzinfo=WIT))

    client.force_login(admin_user)
    isi20 = client.get("/log/", {"dari": "2026-12-20", "sampai": "2026-12-20"}).content.decode()
    assert "LATE/20" in isi20
    assert "EARLY/21" not in isi20

    isi21 = client.get("/log/", {"dari": "2026-12-21", "sampai": "2026-12-21"}).content.decode()
    assert "EARLY/21" in isi21
    assert "LATE/20" not in isi21


def test_pagination_dan_per(client, admin_user):
    for i in range(30):
        catat_aktivitas(admin_user, JenisAktivitas.LOGIN_SUKSES, objek_label=f"PAGE/{i:02d}")
    client.force_login(admin_user)

    isi = client.get("/log/").content.decode()
    assert "Menampilkan 1–25 dari 30" in isi
    assert "page=2" in isi

    isi2 = client.get("/log/", {"page": 2}).content.decode()
    assert "Menampilkan 26–30 dari 30" in isi2

    isi50 = client.get("/log/", {"per": "50"}).content.decode()
    assert "Menampilkan 1–30 dari 30" in isi50


def test_halaman_tidak_memuat_form_post_ubah_hapus(client, admin_user):
    catat_aktivitas(admin_user, JenisAktivitas.LOGIN_SUKSES, objek_label="X/1")
    client.force_login(admin_user)
    isi = client.get("/log/").content.decode()
    assert 'method="post" action="/log/' not in isi
    assert "Hapus Log" not in isi


def test_log_query_count(client, admin_user, petugas_user, django_assert_max_num_queries):
    from apps.core.models import Pengaturan

    Pengaturan.load()
    for i in range(10):
        catat_aktivitas(admin_user, JenisAktivitas.LOGIN_SUKSES, objek_label=f"Q/{i}")
    client.force_login(admin_user)
    with django_assert_max_num_queries(8):
        respons = client.get("/log/")
    assert respons.status_code == 200
