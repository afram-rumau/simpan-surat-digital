from urllib.parse import parse_qs, urlparse

import pytest
from django.core.cache import cache

from apps.arsip.models import ActivityLog, JenisAktivitas
from apps.core.models import Pengaturan

pytestmark = pytest.mark.django_db


def aktifkan_google(settings):
    settings.GOOGLE_CLIENT_ID = "client-id-uji"
    settings.GOOGLE_CLIENT_SECRET = "client-secret-uji"
    p = Pengaturan.load(); p.google_login_aktif = True; p.save()
    cache.clear()


def userinfo(email, sub="sub-1", verified=True):
    return {"email": email, "email_verified": verified, "sub": sub, "name": "Nama Google"}


def test_google_nonaktif_404(client, settings):
    settings.GOOGLE_CLIENT_ID = ""
    settings.GOOGLE_CLIENT_SECRET = ""
    assert client.get("/auth/google/").status_code == 404
    assert client.get("/auth/google/callback/").status_code == 404


def test_google_toggle_aktif_tanpa_kredensial_404(client):
    p = Pengaturan.load(); p.google_login_aktif = True; p.save()
    cache.clear()
    assert client.get("/auth/google/").status_code == 404


def test_google_mulai_redirect_ke_google_dengan_pkce(client, settings):
    aktifkan_google(settings)
    respons = client.get("/auth/google/")
    assert respons.status_code == 302
    parsed = urlparse(respons.url)
    assert parsed.netloc == "accounts.google.com"
    qs = parse_qs(parsed.query)
    assert qs["client_id"] == ["client-id-uji"]
    assert qs["response_type"] == ["code"]
    assert qs["scope"] == ["openid email profile"]
    assert qs["code_challenge_method"] == ["S256"]
    assert qs["state"][0] == client.session["google_state"]
    assert client.session["google_code_verifier"]
    assert qs["redirect_uri"][0].endswith("/auth/google/callback/")


def test_google_callback_state_salah_ditolak(client, settings):
    aktifkan_google(settings)
    respons = client.get("/auth/google/callback/?code=abc&state=palsu")
    assert respons.status_code == 302
    assert respons.url == "/masuk/"
    assert not client.session.get("_auth_user_id")
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_GAGAL).exists()


def test_google_sukses_tautkan_sub_dan_login(client, settings, monkeypatch, admin_user):
    aktifkan_google(settings)
    monkeypatch.setattr(
        "apps.accounts.google.tukar_kode_google",
        lambda request: userinfo("admin@stkip-hermon.ac.id", sub="sub-123"),
    )
    respons = client.get("/auth/google/callback/?code=abc&state=xyz")
    assert respons.status_code == 302
    assert respons.url == "/dashboard/"
    admin_user.refresh_from_db()
    assert admin_user.google_sub == "sub-123"
    assert client.session.get("_auth_user_id") == str(admin_user.pk)
    log = ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_GOOGLE).latest("waktu")
    assert log.user == admin_user
    assert log.ringkasan == "Masuk via Google"


def test_google_email_tidak_terdaftar_ditolak(client, settings, monkeypatch):
    aktifkan_google(settings)
    monkeypatch.setattr(
        "apps.accounts.google.tukar_kode_google",
        lambda request: userinfo("asing@contoh.id", sub="sub-x"),
    )
    respons = client.get("/auth/google/callback/?code=abc&state=xyz", follow=True)
    assert respons.redirect_chain[-1][0] == "/masuk/"
    assert b"belum terdaftar atau nonaktif" in respons.content
    assert not client.session.get("_auth_user_id")
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.LOGIN_GAGAL).exists()


def test_google_akun_nonaktif_ditolak(client, settings, monkeypatch, petugas_user):
    aktifkan_google(settings)
    petugas_user.is_active = False
    petugas_user.save(update_fields=["is_active"])
    monkeypatch.setattr(
        "apps.accounts.google.tukar_kode_google",
        lambda request: userinfo("petugas@stkip-hermon.ac.id", sub="sub-9"),
    )
    respons = client.get("/auth/google/callback/?code=abc&state=xyz", follow=True)
    assert b"belum terdaftar atau nonaktif" in respons.content
    assert not client.session.get("_auth_user_id")


def test_google_email_belum_verifikasi_ditolak(client, settings, monkeypatch, admin_user):
    aktifkan_google(settings)
    monkeypatch.setattr(
        "apps.accounts.google.tukar_kode_google",
        lambda request: userinfo("admin@stkip-hermon.ac.id", sub="sub-1", verified=False),
    )
    respons = client.get("/auth/google/callback/?code=abc&state=xyz", follow=True)
    assert b"belum terverifikasi" in respons.content
    assert not client.session.get("_auth_user_id")
    admin_user.refresh_from_db()
    assert admin_user.google_sub is None


def test_google_sub_berbeda_ditolak(client, settings, monkeypatch, admin_user):
    aktifkan_google(settings)
    admin_user.google_sub = "sub-lama"
    admin_user.save(update_fields=["google_sub"])
    monkeypatch.setattr(
        "apps.accounts.google.tukar_kode_google",
        lambda request: userinfo("admin@stkip-hermon.ac.id", sub="sub-baru"),
    )
    respons = client.get("/auth/google/callback/?code=abc&state=xyz", follow=True)
    assert b"tertaut" in respons.content
    assert not client.session.get("_auth_user_id")
    admin_user.refresh_from_db()
    assert admin_user.google_sub == "sub-lama"


def test_google_peran_mengikuti_akun(client, settings, monkeypatch, petugas_user):
    aktifkan_google(settings)
    monkeypatch.setattr(
        "apps.accounts.google.tukar_kode_google",
        lambda request: userinfo("petugas@stkip-hermon.ac.id", sub="sub-petugas"),
    )
    respons = client.get("/auth/google/callback/?code=abc&state=xyz")
    assert respons.status_code == 302
    assert respons.url == "/dashboard/"
    petugas_user.refresh_from_db()
    assert petugas_user.role == "petugas"
