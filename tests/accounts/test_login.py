import pytest
from django.urls import reverse

from apps.arsip.models import ActivityLog, JenisAktivitas
from apps.core.models import Pengaturan

pytestmark = pytest.mark.django_db

LOGIN_URL = "/masuk/"


def test_login_page_tampil_tanpa_google(client):
    respons = client.get(LOGIN_URL)
    assert respons.status_code == 200
    assert b"Masuk" in respons.content
    assert b"Masuk dengan Google" not in respons.content


def test_login_page_tombol_google_muncul_bila_aktif(client, settings):
    settings.GOOGLE_CLIENT_ID = "client-id"
    settings.GOOGLE_CLIENT_SECRET = "client-secret"
    p = Pengaturan.load(); p.google_login_aktif = True; p.save()
    from django.core.cache import cache

    cache.clear()
    respons = client.get(LOGIN_URL)
    assert b"Masuk dengan Google" in respons.content
    assert b"/auth/google/" in respons.content


def test_login_username_sukses_redirect_admin_ke_dashboard(client, admin_user):
    respons = client.post(LOGIN_URL, {"identifier": "admin", "password": "rahasia123"})
    assert respons.status_code == 302
    assert respons.url == "/dashboard/"
    assert client.session.get("_auth_user_id") == str(admin_user.pk)
    log = ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_SUKSES).latest("waktu")
    assert log.user == admin_user
    assert log.ip_address


def test_login_email_sukses_pengguna_ke_arsip(client, pengguna_user):
    respons = client.post(
        LOGIN_URL,
        {"identifier": "Pengguna@STKIP-Hermon.ac.id", "password": "rahasia123"},
    )
    assert respons.status_code == 302
    assert respons.url == "/surat/"
    assert client.session.get("_auth_user_id") == str(pengguna_user.pk)


def test_login_sandi_salah_dan_log(client, admin_user):
    respons = client.post(LOGIN_URL, {"identifier": "admin", "password": "salahsandi"})
    assert respons.status_code == 200
    assert b"Username/email atau kata sandi salah." in respons.content
    assert not client.session.get("_auth_user_id")
    log = ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_GAGAL).latest("waktu")
    assert log.ringkasan == "Kata sandi salah"
    assert log.objek_label == "admin"


def test_login_akun_nonaktif_ditolak(client, admin_user):
    admin_user.is_active = False
    admin_user.save(update_fields=["is_active"])
    respons = client.post(LOGIN_URL, {"identifier": "admin", "password": "rahasia123"})
    assert respons.status_code == 200
    assert not client.session.get("_auth_user_id")
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_GAGAL).exists()


def test_rate_limit_setelah_5_gagal(client, admin_user):
    for _ in range(5):
        client.post(LOGIN_URL, {"identifier": "admin", "password": "salahsandi"})
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_GAGAL).count() == 5

    respons = client.post(LOGIN_URL, {"identifier": "admin", "password": "rahasia123"})
    assert respons.status_code == 200
    assert b"Terlalu banyak percobaan masuk" in respons.content
    assert not client.session.get("_auth_user_id")
    assert ActivityLog.objects.filter(ringkasan="Diblokir sementara").exists()


def test_login_next_tidak_aman_diabaikan(client, admin_user):
    respons = client.post(
        LOGIN_URL,
        {"identifier": "admin", "password": "rahasia123", "next": "https://evil.example.com/x"},
    )
    assert respons.status_code == 302
    assert respons.url == "/dashboard/"


def test_login_next_aman_digunakan(client, petugas_user):
    respons = client.post(
        LOGIN_URL,
        {"identifier": "petugas", "password": "rahasia123", "next": "/surat/?q=abc"},
    )
    assert respons.status_code == 302
    assert respons.url == "/surat/?q=abc"


def test_logout_post_dan_get_ditolak_405(client, admin_user):
    client.force_login(admin_user)
    assert client.get("/keluar/").status_code == 405
    respons = client.post("/keluar/")
    assert respons.status_code == 302
    assert respons.url == LOGIN_URL
    assert not client.session.get("_auth_user_id")
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.LOGOUT, user=admin_user).exists()


def test_halaman_login_saat_sudah_masuk_diarahkan(client, admin_user):
    client.force_login(admin_user)
    respons = client.get(LOGIN_URL)
    assert respons.status_code == 302
    assert respons.url == "/dashboard/"
