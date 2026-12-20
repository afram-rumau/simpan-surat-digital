from datetime import date, datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

from apps.core.templatetags.ui import (
    angka,
    inisial_nama,
    label_akses,
    label_status,
    label_sumber,
    persen,
    persen_lebar,
    tgl,
    tgl_waktu,
    tgl_waktu_detik,
    ukuran_berkas,
    warna_akses,
)


def test_angka_ribuan():
    assert angka(1248) == "1.248"
    assert angka(0) == "0"
    assert angka(1234567) == "1.234.567"
    assert angka("abc") == "abc"


def test_ukuran_berkas_satuan():
    assert ukuran_berkas(512) == "512 B"
    assert ukuran_berkas(1536) == "1,5 KB"
    assert ukuran_berkas(int(12.4 * 1024 * 1024)) == "12,4 MB"
    assert ukuran_berkas(1024**3) == "1,0 GB"
    assert ukuran_berkas(0) == "0 B"


def test_tgl_indonesia():
    assert tgl(date(2026, 12, 18)) == "18 Des 2026"
    assert tgl(date(2026, 8, 1)) == "01 Agu 2026"
    assert tgl(None) == "-"


def test_tgl_waktu_wit():
    waktu = datetime(2026, 12, 18, 14, 2, tzinfo=ZoneInfo("Asia/Jayapura"))
    assert tgl_waktu(waktu) == "18 Des 2026, 14:02 WIT"
    # 05:02 UTC == 14:02 WIT
    utc = datetime(2026, 12, 18, 5, 2, tzinfo=dt_timezone.utc)
    assert tgl_waktu(utc) == "18 Des 2026, 14:02 WIT"
    assert tgl_waktu(None) == "-"


def test_tgl_waktu_detik_wit():
    utc = datetime(2026, 12, 20, 0, 14, 22, tzinfo=dt_timezone.utc)
    assert tgl_waktu_detik(utc) == "2026-12-20 09:14:22"


def test_persen_koma():
    assert persen(34.58) == "34,6%"
    assert persen(48.0) == "48,0%"
    assert persen(0) == "0,0%"


def test_persen_lebar_titik():
    assert persen_lebar(48.1) == "48.1%"
    assert persen_lebar(150) == "100.0%"
    assert persen_lebar(-5) == "0.0%"


def test_label_dan_warna_akses():
    assert warna_akses("umum") == "badge-umum"
    assert warna_akses("internal") == "badge-internal"
    assert warna_akses("sangat_rahasia") == "badge-rahasia"
    assert warna_akses("lain") == "badge-netral"
    assert label_akses("sangat_rahasia") == "Sangat Rahasia"
    assert label_sumber("scan") == "Scan/Dokumen"
    assert label_status("menunggu") == "Karantina"
    assert label_status("bersih") == "Bersih"


def test_inisial_nama():
    assert inisial_nama("Dr. Markus Wenda") == "DM"
    assert inisial_nama("Siti Rahmawati") == "SR"
    assert inisial_nama("Yohanes") == "YO"
    assert inisial_nama("") == "??"
