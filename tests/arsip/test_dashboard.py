from datetime import date

import pytest

from apps.arsip.models import (
    ActivityLog,
    JenisAktivitas,
    Kategori,
    StatusScan,
    TingkatAkses,
)
from apps.arsip.services.dashboard import rentang_default, statistik_dashboard

pytestmark = pytest.mark.django_db

DES = (date(2026, 12, 1), date(2026, 12, 31))


def bulan(stats, kunci):
    return next(b for b in stats["bulanan"] if b["kunci"] == kunci)


def test_statistik_hanya_surat_terlihat_per_peran(
    admin_user, petugas_user, pimpinan_user, pengguna_user, buat_surat
):
    buat_surat(tingkat_akses=TingkatAkses.UMUM, tanggal_diterima=date(2026, 12, 10))
    buat_surat(tingkat_akses=TingkatAkses.INTERNAL, tanggal_diterima=date(2026, 12, 11))
    buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA, tanggal_diterima=date(2026, 12, 12))

    assert statistik_dashboard(admin_user, *DES)["total"] == 3
    assert statistik_dashboard(pimpinan_user, *DES)["total"] == 3
    assert statistik_dashboard(petugas_user, *DES)["total"] == 2
    assert statistik_dashboard(pengguna_user, *DES)["total"] == 1


def test_statistik_filter_tanggal_diterima(admin_user, buat_surat):
    dec = buat_surat(nomor_surat="DEC/001", tanggal_diterima=date(2026, 12, 10))
    nov = buat_surat(nomor_surat="NOV/001", tanggal_diterima=date(2026, 11, 5))
    buat_surat(nomor_surat="JUN/001", tanggal_diterima=date(2026, 6, 1))

    stats = statistik_dashboard(admin_user, date(2026, 11, 1), date(2026, 12, 31))
    assert stats["total"] == 2
    assert [s.nomor_surat for s in stats["terbaru"]] == ["DEC/001", "NOV/001"]
    assert bulan(stats, "2026-11")["masuk"] == 1
    assert bulan(stats, "2026-12")["masuk"] == 1


def test_sumber_selalu_tiga_dan_persen(admin_user, buat_surat):
    buat_surat(sumber="email")
    buat_surat(sumber="email")
    buat_surat(sumber="whatsapp")
    buat_surat(sumber="scan")
    stats = statistik_dashboard(admin_user, *DES)
    assert [s["kode"] for s in stats["sumber"]] == ["email", "whatsapp", "scan"]
    assert [s["label"] for s in stats["sumber"]] == ["Email", "WhatsApp", "Scan/Dokumen"]
    assert [s["jumlah"] for s in stats["sumber"]] == [2, 1, 1]
    assert [round(s["persen"], 1) for s in stats["sumber"]] == [50.0, 25.0, 25.0]
    assert stats["donat_gradient"].startswith("conic-gradient(")


def test_bulanan_series_dan_terverifikasi(admin_user, buat_surat, buat_lampiran):
    s1 = buat_surat(tanggal_diterima=date(2026, 12, 3))
    buat_lampiran(s1, status=StatusScan.BERSIH)
    buat_lampiran(s1, status=StatusScan.BERSIH)
    s2 = buat_surat(tanggal_diterima=date(2026, 12, 4))
    buat_lampiran(s2, status=StatusScan.BERSIH)
    buat_lampiran(s2, status=StatusScan.MENUNGGU)
    buat_surat(tanggal_diterima=date(2026, 12, 5))  # tanpa lampiran

    stats = statistik_dashboard(admin_user, *DES)
    b = bulan(stats, "2026-12")
    assert b["masuk"] == 3
    assert b["terverifikasi"] == 1


def test_bulanan_maks_12_bulan_terakhir(admin_user):
    stats = statistik_dashboard(admin_user, date(2025, 1, 1), date(2026, 12, 31))
    assert len(stats["bulanan"]) == 12
    assert stats["bulanan"][0]["kunci"] == "2026-01"
    assert stats["bulanan"][-1]["kunci"] == "2026-12"
    assert stats["bulanan"][-1]["label"] == "Des"


def test_kategori_urut_dan_persen_bar(admin_user, buat_surat):
    akademik = Kategori.objects.get(nama="Akademik")
    lain = Kategori.objects.create(nama="Keuangan & Aset")
    for _ in range(3):
        buat_surat(kategori=akademik)
    buat_surat(kategori=lain)
    stats = statistik_dashboard(admin_user, *DES)
    assert [k["nama"] for k in stats["kategori"]] == ["Akademik", "Keuangan & Aset"]
    assert stats["kategori"][0]["jumlah"] == 3
    assert round(stats["kategori"][0]["persen_bar"], 1) == 100.0
    assert round(stats["kategori"][1]["persen_bar"], 1) == 33.3


def test_terbaru_lima(admin_user, buat_surat):
    for i in range(6):
        buat_surat(nomor_surat=f"T/{i}", tanggal_diterima=date(2026, 12, 1 + i))
    stats = statistik_dashboard(admin_user, *DES)
    assert len(stats["terbaru"]) == 5
    assert stats["terbaru"][0].nomor_surat == "T/5"
    assert stats["terbaru"][-1].nomor_surat == "T/1"


def test_data_kosong_tidak_error(admin_user):
    stats = statistik_dashboard(admin_user, *DES)
    assert stats["total"] == 0
    assert len(stats["sumber"]) == 3
    assert all(s["jumlah"] == 0 and s["persen"] == 0.0 for s in stats["sumber"])
    assert len(stats["bulanan"]) == 1 and stats["bulanan"][0]["masuk"] == 0
    assert stats["kategori"] == []
    assert stats["terbaru"] == []
    assert "conic-gradient" in stats["donat_gradient"]


def test_rentang_default():
    dari, sampai = rentang_default()
    assert dari.month == 1 and dari.day == 1
    assert sampai >= dari


def test_dashboard_admin_petugas_pimpinan_200(client, admin_user, petugas_user, pimpinan_user):
    for user in (admin_user, petugas_user, pimpinan_user):
        client.force_login(user)
        assert client.get("/dashboard/").status_code == 200


def test_dashboard_pengguna_redirect_ke_arsip(client, pengguna_user):
    client.force_login(pengguna_user)
    respons = client.get("/dashboard/")
    assert respons.status_code == 302
    assert respons.url == "/surat/"


def test_dashboard_filter_tanggal_get(client, admin_user, buat_surat):
    buat_surat(nomor_surat="DES/001", tanggal_diterima=date(2026, 12, 10))
    buat_surat(nomor_surat="NOV/900", tanggal_diterima=date(2026, 11, 5))
    client.force_login(admin_user)
    isi = client.get("/dashboard/", {"dari": "2026-12-01", "sampai": "2026-12-31"}).content.decode()
    assert "DES/001" in isi
    assert "NOV/900" not in isi


def test_dashboard_tanggal_tidak_valid_pakai_default(client, admin_user):
    client.force_login(admin_user)
    assert client.get("/dashboard/", {"dari": "ngawur", "sampai": "xx"}).status_code == 200


def test_dashboard_log_preview_hanya_admin(client, admin_user, petugas_user, pimpinan_user):
    ActivityLog.objects.create(
        user=admin_user,
        username_snapshot="admin",
        nama_snapshot="Dr. Markus Wenda",
        peran_snapshot="admin",
        jenis=JenisAktivitas.UNGGAH_LAMPIRAN,
        ringkasan="Mengunggah lampiran uji pratinjau",
    )
    client.force_login(admin_user)
    isi_admin = client.get("/dashboard/").content.decode()
    assert "Log Aktivitas Terbaru" in isi_admin
    assert "Mengunggah lampiran uji pratinjau" in isi_admin
    for user in (petugas_user, pimpinan_user):
        client.force_login(user)
        assert "Log Aktivitas Terbaru" not in client.get("/dashboard/").content.decode()


def test_dashboard_menampilkan_grafik_dan_label_bulan(client, admin_user, buat_surat):
    buat_surat(tanggal_diterima=date(2026, 12, 10))
    client.force_login(admin_user)
    isi = client.get(
        "/dashboard/", {"dari": "2026-07-01", "sampai": "2026-12-31"}
    ).content.decode()
    for teks in ["Tren Arsip Bulanan", "Jumlah per Kategori", "Sumber Penerimaan", "Surat Terbaru", "Jul", "Agu", "Des"]:
        assert teks in isi


def test_dashboard_query_count(client, admin_user, buat_surat, django_assert_max_num_queries):
    from apps.core.models import Pengaturan

    Pengaturan.load()  # panaskan cache
    for i in range(6):
        buat_surat(tanggal_diterima=date(2026, 12, 1 + i))
    client.force_login(admin_user)
    with django_assert_max_num_queries(12):
        respons = client.get("/dashboard/", {"dari": "2026-01-01", "sampai": "2026-12-31"})
    assert respons.status_code == 200
