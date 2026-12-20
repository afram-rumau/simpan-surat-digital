from datetime import date

import pytest
from django.template.loader import render_to_string
from django.test import RequestFactory

from apps.core.context_processors import branding
from apps.core.models import Pengaturan

pytestmark = pytest.mark.django_db


def test_context_processor_menyediakan_pengaturan_dan_sampah_admin(admin_user, petugas_user, buat_surat):
    s1 = buat_surat()
    s2 = buat_surat()
    s1.hapus_lunak(admin_user)
    s2.hapus_lunak(admin_user)

    rf = RequestFactory()

    req_admin = rf.get("/surat/")
    req_admin.user = admin_user
    ctx_admin = branding(req_admin)
    assert ctx_admin["pengaturan"].pk == 1
    assert ctx_admin["jumlah_sampah"] == 2
    assert ctx_admin["google_siap"] is False

    req_petugas = rf.get("/surat/")
    req_petugas.user = petugas_user
    assert branding(req_petugas)["jumlah_sampah"] == 0


def _render_shell(user, rf=None):
    rf = rf or RequestFactory()
    request = rf.get("/surat/")
    request.user = user
    pengaturan = Pengaturan.load()
    return render_to_string(
        "base.html",
        {"pengaturan": pengaturan, "google_siap": pengaturan.google_siap, "jumlah_sampah": 0},
        request=request,
    )


def test_shell_admin_menampilkan_semua_menu(admin_user):
    html = _render_shell(admin_user)
    for teks in ["Dashboard", "Arsip Surat", "Tambah Surat", "Kotak Sampah", "Kategori", "Pengguna", "Log Aktivitas", "Pengaturan", "Keluar"]:
        assert teks in html
    assert "Administrasi" in html
    assert "/keluar/" in html


def test_shell_petugas_tanpa_menu_admin(petugas_user):
    html = _render_shell(petugas_user)
    assert "Dashboard" in html
    assert "Tambah Surat" in html
    assert "Kotak Sampah" not in html
    assert "Log Aktivitas" not in html
    assert "Pengaturan" not in html
    assert "Pengguna &amp; Peran" not in html
    assert "Administrasi" not in html


def test_shell_pimpinan_hanya_dashboard_dan_arsip(pimpinan_user):
    html = _render_shell(pimpinan_user)
    assert "Dashboard" in html
    assert "Arsip Surat" in html
    assert "Tambah Surat" not in html
    assert "Kotak Sampah" not in html
    assert "Log Aktivitas" not in html


def test_shell_pengguna_tanpa_dashboard_dan_admin(pengguna_user):
    html = _render_shell(pengguna_user)
    assert "Arsip Surat" in html
    assert "Dashboard" not in html
    assert "Tambah Surat" not in html
    assert "Kotak Sampah" not in html
    assert "Pengaturan" not in html


def test_css_variabel_branding_dari_pengaturan(admin_user):
    p = Pengaturan.load()
    p.warna_primary = "#112233"
    p.warna_accent = "#AABBCC"
    p.save()
    html = _render_shell(admin_user)
    assert "--c-primary: 17 34 51" in html
    assert "--c-accent: 170 187 204" in html


def test_halaman_404_memakai_template(client):
    respons = client.get("/tidak-ada-halaman-ini/")
    assert respons.status_code == 404
    assert b"Halaman Tidak Ditemukan" in respons.content


def test_beranda_mengarahkan_sesuai_peran(client, admin_user, pengguna_user):
    client.force_login(admin_user)
    assert client.get("/").url == "/dashboard/"
    client.force_login(pengguna_user)
    assert client.get("/").url == "/surat/"
