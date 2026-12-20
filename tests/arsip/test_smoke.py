from pathlib import Path

import pytest

from apps.arsip.models import StatusScan, TingkatAkses

pytestmark = pytest.mark.django_db


def test_smoke_semua_halaman_admin(client, admin_user, buat_surat, buat_lampiran, kategori):
    surat = buat_surat(tingkat_akses=TingkatAkses.INTERNAL)
    buat_lampiran(surat, status=StatusScan.BERSIH)
    client.force_login(admin_user)
    for url in [
        "/dashboard/",
        "/surat/",
        "/surat/tambah/",
        f"/surat/{surat.pk}/",
        f"/surat/{surat.pk}/ubah/",
        "/sampah/",
        "/kategori/",
        "/kategori/tambah/",
        f"/kategori/{kategori.pk}/ubah/",
        "/pengguna/",
        "/pengguna/tambah/",
        f"/pengguna/{admin_user.pk}/ubah/",
        "/log/",
        "/pengaturan/",
    ]:
        respons = client.get(url)
        assert respons.status_code == 200, url


def test_smoke_petugas(client, petugas_user, buat_surat):
    surat = buat_surat(tingkat_akses=TingkatAkses.INTERNAL)
    client.force_login(petugas_user)
    for url in ["/dashboard/", "/surat/", "/surat/tambah/", f"/surat/{surat.pk}/"]:
        assert client.get(url).status_code == 200, url
    for url in ["/sampah/", "/kategori/", "/pengguna/", "/log/", "/pengaturan/"]:
        assert client.get(url).status_code == 403, url


def test_smoke_pimpinan(client, pimpinan_user, buat_surat):
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA)
    client.force_login(pimpinan_user)
    for url in ["/dashboard/", "/surat/", f"/surat/{rahasia.pk}/"]:
        assert client.get(url).status_code == 200, url
    assert client.get("/surat/tambah/").status_code == 403
    assert client.get("/pengguna/").status_code == 403


def test_smoke_pengguna(client, pengguna_user, buat_surat):
    umum = buat_surat(tingkat_akses=TingkatAkses.UMUM)
    buat_surat(tingkat_akses=TingkatAkses.INTERNAL)
    client.force_login(pengguna_user)
    for url in ["/surat/", f"/surat/{umum.pk}/"]:
        assert client.get(url).status_code == 200, url
    assert client.get("/").status_code == 302
    assert client.get("/dashboard/").status_code == 302
    assert client.get("/surat/tambah/").status_code == 403


def test_aset_statis_inti_ada():
    base = Path(__file__).resolve().parents[2] / "static"
    for rel in [
        "css/app.css",
        "js/app.js",
        "js/upload.js",
        "vendor/htmx.min.js",
        "vendor/alpine.min.js",
        "vendor/lucide.min.js",
        "fonts/inter-400.woff2",
        "fonts/inter-500.woff2",
        "fonts/inter-600.woff2",
        "fonts/plus-jakarta-sans-600.woff2",
        "fonts/plus-jakarta-sans-700.woff2",
        "fonts/jetbrains-mono-500.woff2",
        "img/branding/logo-vertikal.png",
        "img/branding/logo-horizontal.png",
    ]:
        berkas = base / rel
        assert berkas.exists(), rel
        assert berkas.stat().st_size > 0, rel


def test_tidak_ada_url_cdn_di_template_dan_js():
    akar = Path(__file__).resolve().parents[2]
    berkas_diperiksa = list((akar / "templates").rglob("*.html")) + list((akar / "static" / "js").rglob("*.js"))
    for berkas in berkas_diperiksa:
        isi = berkas.read_text(encoding="utf-8")
        assert "cdn." not in isi, f"{berkas} memuat URL CDN"
        assert "unpkg.com" not in isi, f"{berkas} memuat unpkg"
        assert "fonts.googleapis.com" not in isi, f"{berkas} memuat Google Fonts CDN"


def test_beranda_redirect_semua_peran(client, admin_user, petugas_user, pimpinan_user, pengguna_user):
    client.force_login(admin_user)
    assert client.get("/").url == "/dashboard/"
    client.force_login(petugas_user)
    assert client.get("/").url == "/dashboard/"
    client.force_login(pimpinan_user)
    assert client.get("/").url == "/dashboard/"
    client.force_login(pengguna_user)
    assert client.get("/").url == "/surat/"
