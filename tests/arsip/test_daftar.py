from datetime import date

import pytest

from apps.arsip.models import Kategori, SumberPenerimaan, TingkatAkses

pytestmark = pytest.mark.django_db


@pytest.fixture
def data_arsip(buat_surat):
    akademik = Kategori.objects.get(nama="Akademik")
    keuangan = Kategori.objects.create(nama="Keuangan & Aset", deskripsi="RAB")
    s_umum = buat_surat(
        nomor_surat="114/LLDIKTI14/2026",
        perihal="Edaran Jadwal Pelaporan PDDIKTI",
        pengirim="LLDIKTI Wilayah XIV",
        lokasi_fisik="Lemari A-02",
        kategori=akademik,
        sumber=SumberPenerimaan.EMAIL,
        tingkat_akses=TingkatAkses.UMUM,
        tanggal_diterima=date(2026, 12, 18),
    )
    s_internal = buat_surat(
        nomor_surat="048/YPK-HT/XII/2026",
        perihal="Rencana Anggaran Belanja Kampus 2027",
        pengirim="Yayasan Hermon",
        lokasi_fisik="Lemari B2 / Rak 04",
        kategori=keuangan,
        sumber=SumberPenerimaan.SCAN,
        tingkat_akses=TingkatAkses.INTERNAL,
        tanggal_diterima=date(2026, 12, 16),
    )
    s_rahasia = buat_surat(
        nomor_surat="009/SENAT-RHS/2026",
        perihal="Berita Acara Evaluasi Dosen Tetap",
        pengirim="Senat Akademik",
        lokasi_fisik="Brankas Pimpinan 01",
        kategori=akademik,
        sumber=SumberPenerimaan.WHATSAPP,
        tingkat_akses=TingkatAkses.SANGAT_RAHASIA,
        tanggal_diterima=date(2026, 12, 12),
    )
    return {"umum": s_umum, "internal": s_internal, "rahasia": s_rahasia, "akademik": akademik, "keuangan": keuangan}


def test_admin_melihat_semua_aktif(client, admin_user, data_arsip, buat_surat):
    terhapus = buat_surat(nomor_surat="TERHAPUS/001", perihal="Surat terhapus")
    terhapus.hapus_lunak(admin_user)
    client.force_login(admin_user)
    respons = client.get("/surat/")
    assert respons.status_code == 200
    isi = respons.content.decode()
    for nomor in ["114/LLDIKTI14/2026", "048/YPK-HT/XII/2026", "009/SENAT-RHS/2026"]:
        assert nomor in isi
    assert "TERHAPUS/001" not in isi


def test_petugas_tanpa_rahasia(client, petugas_user, data_arsip):
    client.force_login(petugas_user)
    isi = client.get("/surat/").content.decode()
    assert "114/LLDIKTI14/2026" in isi
    assert "048/YPK-HT/XII/2026" in isi
    assert "009/SENAT-RHS/2026" not in isi


def test_pimpinan_melihat_semua(client, pimpinan_user, data_arsip):
    client.force_login(pimpinan_user)
    isi = client.get("/surat/").content.decode()
    for nomor in ["114/LLDIKTI14/2026", "048/YPK-HT/XII/2026", "009/SENAT-RHS/2026"]:
        assert nomor in isi
    assert "Tambah Surat Baru" not in isi


def test_pengguna_hanya_umum_dan_template_umum(client, pengguna_user, data_arsip):
    client.force_login(pengguna_user)
    respons = client.get("/surat/")
    assert respons.status_code == 200
    isi = respons.content.decode()
    assert "Arsip Surat Umum" in isi
    assert "114/LLDIKTI14/2026" in isi
    assert "048/YPK-HT/XII/2026" not in isi
    assert "009/SENAT-RHS/2026" not in isi
    assert "Tambah Surat Baru" not in isi
    assert "/surat/tambah/" not in isi


def test_anonim_redirect_login(client, data_arsip):
    respons = client.get("/surat/")
    assert respons.status_code == 302
    assert respons.url.startswith("/masuk/?next=")


@pytest.mark.parametrize(
    "kunci,nilai,nomor",
    [
        ("q", "PDDIKTI", "114/LLDIKTI14/2026"),
        ("q", "LLDIKTI Wilayah", "114/LLDIKTI14/2026"),
        ("q", "Brankas Pimpinan", "009/SENAT-RHS/2026"),
        ("q", "048/YPK", "048/YPK-HT/XII/2026"),
    ],
)
def test_cari_nomor_perihal_pengirim_lokasi(client, admin_user, data_arsip, kunci, nilai, nomor):
    client.force_login(admin_user)
    isi = client.get("/surat/", {kunci: nilai}).content.decode()
    assert nomor in isi
    lain = {"114/LLDIKTI14/2026", "048/YPK-HT/XII/2026", "009/SENAT-RHS/2026"} - {nomor}
    for n in lain:
        assert n not in isi


def test_filter_kategori_sumber_akses_tanggal(client, admin_user, data_arsip):
    client.force_login(admin_user)

    isi = client.get("/surat/", {"kategori": data_arsip["keuangan"].pk}).content.decode()
    assert "048/YPK-HT/XII/2026" in isi and "114/LLDIKTI14/2026" not in isi

    isi = client.get("/surat/", {"sumber": "whatsapp"}).content.decode()
    assert "009/SENAT-RHS/2026" in isi and "114/LLDIKTI14/2026" not in isi

    isi = client.get("/surat/", {"akses": "internal"}).content.decode()
    assert "048/YPK-HT/XII/2026" in isi and "114/LLDIKTI14/2026" not in isi

    isi = client.get("/surat/", {"dari": "2026-12-15", "sampai": "2026-12-17"}).content.decode()
    assert "048/YPK-HT/XII/2026" in isi
    assert "114/LLDIKTI14/2026" not in isi
    assert "009/SENAT-RHS/2026" not in isi


def test_petugas_filter_akses_rahasia_diabaikan(client, petugas_user, data_arsip):
    client.force_login(petugas_user)
    respons = client.get("/surat/", {"akses": "sangat_rahasia"})
    assert respons.status_code == 200
    isi = respons.content.decode()
    assert "009/SENAT-RHS/2026" not in isi


def test_pagination_dan_per_halaman(client, admin_user, buat_surat):
    for i in range(12):
        buat_surat(nomor_surat=f"PAGE/{i:02d}/2026", perihal=f"Surat halaman {i:02d}")
    client.force_login(admin_user)

    isi = client.get("/surat/").content.decode()
    assert "Menampilkan 1–10 dari 12 surat" in isi
    assert "PAGE/11/2026" in isi  # terbaru (tanggal sama → id terbesar) di halaman 1
    assert "page=2" in isi

    isi2 = client.get("/surat/", {"page": 2}).content.decode()
    assert "Menampilkan 11–12 dari 12 surat" in isi2

    isi25 = client.get("/surat/", {"per": "25"}).content.decode()
    assert "Menampilkan 1–12 dari 12 surat" in isi25


def test_pagination_mempertahankan_filter(client, admin_user, buat_surat):
    for i in range(12):
        buat_surat(nomor_surat=f"FILTER/{i:02d}/2026", perihal=f"Uji filter {i:02d}")
    client.force_login(admin_user)
    isi = client.get("/surat/", {"q": "Uji filter", "per": "10"}).content.decode()
    assert "q=Uji+filter" in isi or "q=Uji%20filter" in isi
    assert "per=10" in isi
    assert "page=2" in isi


def test_cari_karakter_khusus_aman(client, admin_user, data_arsip):
    client.force_login(admin_user)
    respons = client.get("/surat/", {"q": "%_'\"\\"})
    assert respons.status_code == 200


def test_htmx_mengembalikan_partial(client, admin_user, data_arsip):
    client.force_login(admin_user)
    respons = client.get("/surat/", HTTP_HX_REQUEST="true")
    assert respons.status_code == 200
    isi = respons.content.decode()
    assert "<html" not in isi
    assert "114/LLDIKTI14/2026" in isi


def test_tombol_tambah_hanya_admin_petugas(client, admin_user, petugas_user, data_arsip):
    client.force_login(admin_user)
    assert "Tambah Surat Baru" in client.get("/surat/").content.decode()
    client.force_login(petugas_user)
    assert "Tambah Surat Baru" in client.get("/surat/").content.decode()


def test_query_count_daftar(client, admin_user, data_arsip, django_assert_max_num_queries):
    client.force_login(admin_user)
    with django_assert_max_num_queries(10):
        respons = client.get("/surat/")
    assert respons.status_code == 200
