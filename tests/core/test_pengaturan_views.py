import io
import os

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.arsip.models import ActivityLog, JenisAktivitas
from apps.core.models import Pengaturan

pytestmark = pytest.mark.django_db


def png_bytes(warna="#0E2841", ukuran=(24, 24)):
    buf = io.BytesIO()
    Image.new("RGB", ukuran, warna).save(buf, "PNG")
    return buf.getvalue()


def data_branding(**override):
    data = {
        "bagian": "branding",
        "nama_aplikasi": "Arsip Kampus STKIP Hermon",
        "warna_primary": "#112233",
        "warna_accent": "#AABBCC",
        "warna_surface": "#FAFAFA",
    }
    data.update(override)
    return data


def test_pengaturan_hanya_admin_403_untuk_lain(client, petugas_user, pimpinan_user, pengguna_user):
    for user in (petugas_user, pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.get("/pengaturan/").status_code == 403
        assert client.post("/pengaturan/", data_branding()).status_code == 403


def test_halaman_menampilkan_form_dan_info_sistem(client, admin_user):
    client.force_login(admin_user)
    isi = client.get("/pengaturan/").content.decode()
    for teks in [
        "Branding &amp; Identitas",
        "Logo Vertikal (Halaman Login)",
        "Logo Horizontal (Header &amp; Sidebar)",
        "Primary Navy",
        "#0E2841",
        "#FFD100",
        "#FFFFFF",
        "Masuk dengan Google",
        "Redirect URI",
        "/auth/google/callback/",
        "Kesehatan Sistem &amp; Penyimpanan",
        "Kapasitas HDD",
    ]:
        assert teks in isi


def test_simpan_branding_nama_dan_warna_dan_log(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    client.force_login(admin_user)
    respons = client.post("/pengaturan/", data_branding())
    assert respons.status_code == 302
    assert respons.url == "/pengaturan/"
    p = Pengaturan.load()
    assert p.nama_aplikasi == "Arsip Kampus STKIP Hermon"
    assert p.warna_primary == "#112233"
    assert p.warna_accent == "#AABBCC"
    assert p.warna_surface == "#FAFAFA"
    assert p.updated_by == admin_user

    isi = client.get("/pengaturan/").content.decode()
    assert "--c-primary: 17 34 51" in isi
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UBAH_BRANDING)
    assert log.user == admin_user


def test_simpan_logo_vertikal_valid_dan_branding_logo_menyajikan(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    isi_png = png_bytes()
    client.force_login(admin_user)
    respons = client.post(
        "/pengaturan/",
        data_branding(logo_vertikal=SimpleUploadedFile("logo.png", isi_png, content_type="image/png")),
    )
    assert respons.status_code == 302
    p = Pengaturan.load()
    assert p.logo_vertikal
    assert p.logo_vertikal_url and p.logo_vertikal_url.startswith("/branding/vertikal/")
    assert os.path.exists(p.logo_vertikal.path)
    assert str(tmp_path) in p.logo_vertikal.path

    # akses publik tanpa login
    client.logout()
    r_logo = client.get("/branding/vertikal/")
    assert r_logo.status_code == 200
    assert r_logo["Content-Type"] == "image/png"
    assert b"".join(r_logo.streaming_content) == isi_png

    isi_login = client.get("/masuk/").content.decode()
    assert "/branding/vertikal/" in isi_login
    assert "img/branding/logo-vertikal.png" not in isi_login


def test_logo_terlalu_besar_ditolak(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    besar = os.urandom(1200 * 1200 * 3)
    buf = io.BytesIO()
    Image.frombytes("RGB", (1200, 1200), besar).save(buf, "PNG")
    isi_besar = buf.getvalue()
    assert len(isi_besar) > 2 * 1024 * 1024
    client.force_login(admin_user)
    respons = client.post(
        "/pengaturan/",
        data_branding(logo_vertikal=SimpleUploadedFile("besar.png", isi_besar, content_type="image/png")),
    )
    assert respons.status_code == 200
    assert "logo_vertikal" in respons.context["branding_form"].errors
    assert not Pengaturan.load().logo_vertikal


def test_logo_bukan_gambar_ditolak(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    client.force_login(admin_user)
    respons = client.post(
        "/pengaturan/",
        data_branding(logo_vertikal=SimpleUploadedFile("logo.png", b"bukan gambar", content_type="image/png")),
    )
    assert respons.status_code == 200
    assert "logo_vertikal" in respons.context["branding_form"].errors
    assert not Pengaturan.load().logo_vertikal


def test_branding_logo_404_bila_kosong_dan_akses_publik(client, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    assert client.get("/branding/vertikal/").status_code == 404
    assert client.get("/branding/horizontal/").status_code == 404
    assert client.get("/branding/lain/").status_code == 404


def test_google_toggle_on_tanpa_kredensial_error_dan_tetap_false(client, admin_user, settings):
    settings.GOOGLE_CLIENT_ID = ""
    settings.GOOGLE_CLIENT_SECRET = ""
    client.force_login(admin_user)
    respons = client.post("/pengaturan/", {"bagian": "google", "google_login_aktif": "on"})
    assert respons.status_code == 200
    assert b"Kredensial Google" in respons.content
    assert Pengaturan.load().google_login_aktif is False


def test_google_toggle_on_dengan_kredensial_tersimpan_dan_tombol_login_muncul(
    client, admin_user, settings, tmp_path
):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    settings.GOOGLE_CLIENT_ID = "client-id-uji"
    settings.GOOGLE_CLIENT_SECRET = "client-secret-uji"
    client.force_login(admin_user)
    respons = client.post("/pengaturan/", {"bagian": "google", "google_login_aktif": "on"})
    assert respons.status_code == 302
    assert Pengaturan.load().google_login_aktif is True
    cache.clear()

    client.logout()
    isi_login = client.get("/masuk/").content.decode()
    assert "Masuk dengan Google" in isi_login
    assert client.get("/auth/google/").status_code == 302


def test_google_toggle_off_dan_log(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    settings.GOOGLE_CLIENT_ID = "id"
    settings.GOOGLE_CLIENT_SECRET = "secret"
    p = Pengaturan.load()
    p.google_login_aktif = True
    p.save()
    client.force_login(admin_user)
    respons = client.post("/pengaturan/", {"bagian": "google"})
    assert respons.status_code == 302
    assert Pengaturan.load().google_login_aktif is False
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UBAH_PENGATURAN)
    assert "nonaktif" in log.ringkasan


def test_warna_hex_tidak_valid_ditolak(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    client.force_login(admin_user)
    respons = client.post("/pengaturan/", data_branding(warna_primary="biru"))
    assert respons.status_code == 200
    assert "warna_primary" in respons.context["branding_form"].errors
    assert Pengaturan.load().warna_primary == "#0E2841"


def test_disk_dan_status_pemindai_tampil(client, admin_user):
    client.force_login(admin_user)
    isi = client.get("/pengaturan/").content.decode()
    assert "Status Pemindai" in isi or "Pemindai" in isi
    assert "dev-noop" in isi
    assert "Karantina" in isi
    assert "Jadwal Pencadangan Mingguan" in isi


def test_nilai_warna_tidak_valid_tidak_masuk_ekspresi_alpine(client, admin_user, settings, tmp_path):
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    client.force_login(admin_user)
    jahat = "'};alert(1);//"
    respons = client.post("/pengaturan/", data_branding(warna_primary=jahat))
    assert respons.status_code == 200
    isi = respons.content.decode()
    assert "x-data=\"{ warna: '" not in isi
    assert "x-data=\"{ warna: &#x27;" not in isi
    assert "x-data=\"{ warna: $el.dataset.warna }\"" in isi
