import io
import os
import zipfile
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.arsip.models import (
    ActivityLog,
    JenisAktivitas,
    StatusScan,
    StatusUnggahan,
    UnggahanSementara,
)
from apps.arsip.services import unggahan as layanan

pytestmark = pytest.mark.django_db


def zip_berpassword_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("rahasia.txt", "isi")
    data = bytearray(buf.getvalue())
    i = 0
    while True:
        i = data.find(b"PK\x03\x04", i)
        if i < 0:
            break
        data[i + 6] |= 0x01
        i += 4
    i = 0
    while True:
        i = data.find(b"PK\x01\x02", i)
        if i < 0:
            break
        data[i + 8] |= 0x01
        i += 4
    return bytes(data)


def zip_biasa_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("dokumen.txt", "isi biasa")
    return buf.getvalue()


def unggah(user, nama, isi: bytes):
    u = layanan.mulai_unggahan(user, nama, len(isi))
    layanan.simpan_potongan(u, 0, isi)
    return layanan.selesaikan_unggahan(u)


def test_mulai_validasi_ekstensi_dan_ukuran(admin_user):
    with pytest.raises(layanan.ValidasiUnggahan, match="Format berkas tidak diizinkan"):
        layanan.mulai_unggahan(admin_user, "virus.exe", 100)
    with pytest.raises(layanan.ValidasiUnggahan, match="tidak valid"):
        layanan.mulai_unggahan(admin_user, "a.pdf", 0)
    with pytest.raises(layanan.ValidasiUnggahan):
        layanan.mulai_unggahan(admin_user, "a.pdf", -5)
    u = layanan.mulai_unggahan(admin_user, "A.PDF", 100)
    assert u.ekstensi == "pdf"
    assert u.nama_asli == "A.PDF"
    assert u.status == StatusUnggahan.MENGUNGGAH
    assert u.file.name == f"staging/{u.id.hex}"


def test_nama_berkas_traversal_dinormalkan(admin_user):
    u1 = layanan.mulai_unggahan(admin_user, "../../evil.pdf", 10)
    assert u1.nama_asli == "evil.pdf"
    u2 = layanan.mulai_unggahan(admin_user, "a\\b\\c.docx", 10)
    assert u2.nama_asli == "c.docx"
    assert layanan.nama_aman("..") == "berkas"
    assert ".." not in u1.file.name and u1.file.name == f"staging/{u1.id.hex}"


def test_potongan_urutan_dan_offset(admin_user, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    u = layanan.mulai_unggahan(admin_user, "a.pdf", 8)
    assert layanan.simpan_potongan(u, 0, b"1234") == 4
    with pytest.raises(layanan.ValidasiUnggahan, match="Urutan potongan"):
        layanan.simpan_potongan(u, 0, b"5678")
    with pytest.raises(layanan.ValidasiUnggahan, match="Urutan potongan"):
        layanan.simpan_potongan(u, 5, b"5678")
    assert layanan.simpan_potongan(u, 4, b"5678") == 8
    assert os.path.getsize(layanan.private_storage.path(u.file.name)) == 8


def test_potongan_melebihi_klaim_dan_terlalu_besar_ditolak(admin_user, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    settings.UPLOAD_CHUNK_MAX_BYTES = 8
    u = layanan.mulai_unggahan(admin_user, "a.pdf", 6)
    with pytest.raises(layanan.ValidasiUnggahan, match="terlalu besar"):
        layanan.simpan_potongan(u, 0, b"123456789")
    with pytest.raises(layanan.ValidasiUnggahan, match="kosong"):
        layanan.simpan_potongan(u, 0, b"")
    with pytest.raises(layanan.ValidasiUnggahan, match="Melebihi ukuran"):
        layanan.simpan_potongan(u, 0, b"1234567")


def test_selesai_sha256_dan_bersih_inline_dev_noop(admin_user, scan_dev):
    import hashlib

    isi = b"%PDF-1.4 isi dokumen uji"
    u = unggah(admin_user, "surat.pdf", isi)
    u.refresh_from_db()
    assert u.status == StatusUnggahan.BERSIH
    assert u.sha256 == hashlib.sha256(isi).hexdigest()
    assert u.scan_selesai_at is not None


def test_selesai_ukuran_belum_lengkap_ditolak(admin_user, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    u = layanan.mulai_unggahan(admin_user, "a.pdf", 10)
    layanan.simpan_potongan(u, 0, b"1234")
    with pytest.raises(layanan.ValidasiUnggahan, match="belum lengkap"):
        layanan.selesaikan_unggahan(u)


def test_zip_berpassword_ditolak(admin_user, scan_dev):
    isi = zip_berpassword_bytes()
    u = unggah(admin_user, "rahasia.zip", isi)
    u.refresh_from_db()
    assert u.status == StatusUnggahan.DITOLAK
    assert u.alasan_ditolak == "Berpassword"
    assert not layanan.private_storage.exists(u.file.name)
    log = ActivityLog.objects.filter(jenis=JenisAktivitas.TOLAK_BERKAS).latest("waktu")
    assert "rahasia.zip" in log.ringkasan


def test_zip_biasa_lolos(admin_user, scan_dev):
    u = unggah(admin_user, "dokumen.zip", zip_biasa_bytes())
    u.refresh_from_db()
    assert u.status == StatusUnggahan.BERSIH


def test_zip_rusak_ditolak(admin_user, scan_dev):
    u = unggah(admin_user, "rusak.zip", b"PK\x03\x04 bukan zip yang benar")
    u.refresh_from_db()
    assert u.status == StatusUnggahan.DITOLAK
    assert u.alasan_ditolak == "Arsip rusak"


def test_rar_berpassword_ditolak(admin_user, scan_dev, monkeypatch):
    class RarPalsu:
        def __init__(self, path):
            pass

        def needs_password(self):
            return True

        def infolist(self):
            return [object()]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr("apps.arsip.services.unggahan.rarfile.RarFile", RarPalsu)
    isi = b"Rar!\x1a\x07\x00" + b"\x00" * 32
    u = unggah(admin_user, "terkunci.rar", isi)
    u.refresh_from_db()
    assert u.status == StatusUnggahan.DITOLAK
    assert u.alasan_ditolak == "Berpassword"


def test_rar_rusak_ditolak(admin_user, scan_dev):
    isi = b"Rar!\x1a\x07\x00" + b"garbage data"
    u = unggah(admin_user, "rusak.rar", isi)
    u.refresh_from_db()
    assert u.status == StatusUnggahan.DITOLAK
    assert u.alasan_ditolak == "Arsip RAR rusak"


def test_pdf_palsu_ditolak(admin_user, scan_dev):
    u = unggah(admin_user, "palsu.pdf", b"bukan pdf sama sekali")
    u.refresh_from_db()
    assert u.status == StatusUnggahan.DITOLAK
    assert u.alasan_ditolak == "Berkas PDF tidak valid."


def test_gambar_tidak_valid_ditolak(admin_user, scan_dev):
    u = unggah(admin_user, "foto.png", b"bukan gambar")
    u.refresh_from_db()
    assert u.status == StatusUnggahan.DITOLAK
    assert u.alasan_ditolak == "Berkas gambar tidak valid."


def test_kuota_dihitung_dari_staging_dan_lampiran_lama(admin_user, scan_dev, buat_surat, buat_lampiran, settings):
    settings.LAMPIRAN_MAKS_TOTAL_BYTES = 100
    surat = buat_surat()
    lain = buat_surat()
    buat_lampiran(surat, isi=b"x" * 30, status=StatusScan.BERSIH)
    buat_lampiran(lain, isi=b"y" * 30, status=StatusScan.BERSIH)

    layanan.mulai_unggahan(admin_user, "a.pdf", 40)  # staging 40
    # 30 (lampiran surat) + 40 (staging) + 31 = 101 > 100
    with pytest.raises(layanan.ValidasiUnggahan, match="melebihi batas 1 GB"):
        layanan.mulai_unggahan(admin_user, "b.pdf", 31, surat=surat)

    # tepat 1 GB (di sini 100 byte) diterima
    u_ok = layanan.mulai_unggahan(admin_user, "c.pdf", 30, surat=surat)
    assert u_ok.ukuran_diklaim == 30

    # lebih 1 byte ditolak
    with pytest.raises(layanan.ValidasiUnggahan):
        layanan.mulai_unggahan(admin_user, "d.pdf", 1, surat=surat)


def test_kuota_ditolak_tidak_dihitung(admin_user, scan_dev):
    from django.test import override_settings

    with override_settings(LAMPIRAN_MAKS_TOTAL_BYTES=100):
        layanan.mulai_unggahan(admin_user, "ditolak.zip", 90)  # status masih mengunggah → dihitung
        UnggahanSementara.objects.all().update(status=StatusUnggahan.DITOLAK)
        u = layanan.mulai_unggahan(admin_user, "baru.pdf", 90)
        assert u.ukuran_diklaim == 90


def test_konversi_ke_lampiran_memindahkan_berkas(admin_user, scan_dev, buat_surat):
    surat = buat_surat()
    u = unggah(admin_user, "surat.pdf", b"%PDF-1.4 isi konversi")
    lampiran = layanan.konversi_ke_lampiran(u, surat, admin_user)
    assert lampiran.surat == surat
    assert lampiran.nama_asli == "surat.pdf"
    assert lampiran.status_scan == StatusScan.BERSIH
    assert lampiran.file.name.startswith("lampiran/") and lampiran.file.name.endswith(".pdf")
    assert layanan.private_storage.exists(lampiran.file.name)
    assert not UnggahanSementara.objects.filter(pk=u.pk).exists()


def test_konversi_menolak_status_ditolak_dan_mengunggah(admin_user, scan_dev, buat_surat):
    surat = buat_surat()
    u = unggah(admin_user, "palsu.pdf", b"bukan pdf")
    with pytest.raises(layanan.ValidasiUnggahan):
        layanan.konversi_ke_lampiran(u, surat, admin_user)


def test_batalkan_dan_bersihkan_kedaluwarsa(admin_user, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    u1 = layanan.mulai_unggahan(admin_user, "a.pdf", 4)
    layanan.simpan_potongan(u1, 0, b"1234")
    nama_berkas = u1.file.name
    u1_id = u1.pk
    layanan.batalkan_unggahan(u1)
    assert not UnggahanSementara.objects.filter(pk=u1_id).exists()
    assert not layanan.private_storage.exists(nama_berkas)

    u2 = layanan.mulai_unggahan(admin_user, "b.pdf", 4)
    layanan.simpan_potongan(u2, 0, b"1234")
    u3 = layanan.mulai_unggahan(admin_user, "c.pdf", 4)
    UnggahanSementara.objects.filter(pk__in=[u2.pk, u3.pk]).update(
        kedaluwarsa_pada=timezone.now() - timedelta(hours=1)
    )
    jumlah = layanan.bersihkan_kedaluwarsa()
    assert jumlah == 2
    assert UnggahanSementara.objects.count() == 0
