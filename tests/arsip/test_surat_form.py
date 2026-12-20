import io
import os
import zipfile

import pytest
from django.test import override_settings

from apps.arsip.models import (
    ActivityLog,
    JenisAktivitas,
    Kategori,
    Lampiran,
    StatusScan,
    StatusUnggahan,
    Surat,
    UnggahanSementara,
)
from apps.arsip.services import unggahan as layanan

pytestmark = pytest.mark.django_db


def zip_berpassword_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("rahasia.txt", "isi")
    data = bytearray(buf.getvalue())
    for sig, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        i = 0
        while True:
            i = data.find(sig, i)
            if i < 0:
                break
            data[i + offset] |= 0x01
            i += 4
    return bytes(data)


def buat_staging(user, nama="lampiran.pdf", isi=b"%PDF-1.4 isi berkas"):
    u = layanan.mulai_unggahan(user, nama, len(isi))
    layanan.simpan_potongan(u, 0, isi)
    return layanan.selesaikan_unggahan(u)


def data_form(kategori, **override):
    data = {
        "nomor_surat": "052/STKIP-HT/XII/2026",
        "kategori": kategori.pk,
        "perihal": "Perihal surat baru",
        "pengirim": "Pengirim surat baru",
        "tanggal_surat": "2026-12-18",
        "tanggal_diterima": "2026-12-20",
        "sumber": "email",
        "tingkat_akses": "umum",
        "lokasi_fisik": "Lemari A1 / Rak 02",
        "deskripsi": "Catatan",
    }
    data.update(override)
    return data


def test_form_tambah_tampil_untuk_admin_petugas_403_untuk_lain(
    client, admin_user, petugas_user, pimpinan_user, pengguna_user
):
    for user in (admin_user, petugas_user):
        client.force_login(user)
        assert client.get("/surat/tambah/").status_code == 200
    for user in (pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.get("/surat/tambah/").status_code == 403
    client.logout()
    respons = client.get("/surat/tambah/")
    assert respons.status_code == 302
    assert respons.url.startswith("/masuk/?next=")


def test_tambah_surat_admin_sukses_dan_log(client, admin_user, kategori):
    client.force_login(admin_user)
    respons = client.post("/surat/tambah/", data_form(kategori))
    assert respons.status_code == 302
    surat = Surat.objects.get(nomor_surat="052/STKIP-HT/XII/2026")
    assert respons.url == f"/surat/{surat.pk}/"
    assert surat.created_by == admin_user
    assert surat.updated_by == admin_user
    assert surat.kategori == kategori
    log = ActivityLog.objects.get(jenis=JenisAktivitas.TAMBAH_SURAT)
    assert log.user == admin_user
    assert log.objek_label == "052/STKIP-HT/XII/2026"
    assert "Sumber: Email" in log.ringkasan and "Akses: Umum" in log.ringkasan


def test_petugas_tambah_umum_dan_internal_sukses(client, petugas_user, kategori):
    client.force_login(petugas_user)
    r1 = client.post("/surat/tambah/", data_form(kategori, nomor_surat="PET/001", tingkat_akses="umum"))
    assert r1.status_code == 302
    r2 = client.post("/surat/tambah/", data_form(kategori, nomor_surat="PET/002", tingkat_akses="internal"))
    assert r2.status_code == 302
    assert Surat.objects.filter(created_by=petugas_user, tingkat_akses="internal").exists()


def test_petugas_tidak_bisa_sangat_rahasia(client, petugas_user, kategori):
    client.force_login(petugas_user)
    respons = client.post("/surat/tambah/", data_form(kategori, tingkat_akses="sangat_rahasia"))
    assert respons.status_code == 200
    assert not Surat.objects.filter(tingkat_akses="sangat_rahasia").exists()
    assert b"Petugas tidak dapat mengarsipkan surat Sangat Rahasia." in respons.content


def test_pilihan_akses_petugas_tanpa_rahasia_di_html(client, admin_user, petugas_user):
    client.force_login(admin_user)
    isi_admin = client.get("/surat/tambah/").content.decode()
    assert 'value="sangat_rahasia"' in isi_admin
    client.force_login(petugas_user)
    isi_petugas = client.get("/surat/tambah/").content.decode()
    assert 'value="umum"' in isi_petugas
    assert 'value="internal"' in isi_petugas
    assert 'value="sangat_rahasia"' not in isi_petugas


def test_simpan_dengan_unggahan_bersih_konversi_dan_file_pindah(client, admin_user, kategori, scan_dev):
    u = buat_staging(admin_user, "SK_Akademik.pdf", b"%PDF-1.4 isi akademik")
    assert u.status == StatusUnggahan.BERSIH
    client.force_login(admin_user)
    respons = client.post(
        "/surat/tambah/", {**data_form(kategori), "unggahan_ids": [str(u.id)]}
    )
    assert respons.status_code == 302
    surat = Surat.objects.get(nomor_surat="052/STKIP-HT/XII/2026")
    lampiran = Lampiran.objects.get(surat=surat)
    assert lampiran.nama_asli == "SK_Akademik.pdf"
    assert lampiran.status_scan == StatusScan.BERSIH
    assert lampiran.file.name.startswith("lampiran/")
    assert layanan.private_storage.exists(lampiran.file.name)
    assert not UnggahanSementara.objects.filter(pk=u.id).exists()
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UNGGAH_LAMPIRAN)
    assert log.objek_label == "052/STKIP-HT/XII/2026"
    assert "PDF" in log.ringkasan and "Status: Bersih" in log.ringkasan


def test_simpan_mengabaikan_unggahan_ditolak(client, admin_user, kategori, scan_dev):
    u = buat_staging(admin_user, "terkunci.zip", zip_berpassword_bytes())
    assert u.status == StatusUnggahan.DITOLAK
    client.force_login(admin_user)
    respons = client.post(
        "/surat/tambah/", {**data_form(kategori), "unggahan_ids": [str(u.id)]}
    )
    assert respons.status_code == 302
    surat = Surat.objects.get(nomor_surat="052/STKIP-HT/XII/2026")
    assert surat.lampiran.count() == 0


def test_unggahan_ids_milik_pengguna_lain_ditolak(client, admin_user, petugas_user, kategori, scan_dev):
    u = buat_staging(petugas_user, "milik_petugas.pdf")
    client.force_login(admin_user)
    respons = client.post(
        "/surat/tambah/", {**data_form(kategori), "unggahan_ids": [str(u.id)]}
    )
    assert respons.status_code == 200
    assert not Surat.objects.filter(nomor_surat="052/STKIP-HT/XII/2026").exists()
    assert b"tidak valid" in respons.content
    assert UnggahanSementara.objects.filter(pk=u.id).exists()


def test_melebihi_kuota_ditolak(client, admin_user, kategori, scan_dev):
    u = buat_staging(admin_user, "besar.pdf", b"%PDF-1.4 " + b"x" * 50)
    client.force_login(admin_user)
    with override_settings(LAMPIRAN_MAKS_TOTAL_BYTES=20):
        respons = client.post(
            "/surat/tambah/", {**data_form(kategori), "unggahan_ids": [str(u.id)]}
        )
    assert respons.status_code == 200
    assert not Surat.objects.filter(nomor_surat="052/STKIP-HT/XII/2026").exists()
    assert b"Total lampiran melebihi batas 1 GB per surat." in respons.content


def test_ubah_hanya_admin(client, admin_user, petugas_user, buat_surat, kategori):
    surat = buat_surat()
    client.force_login(petugas_user)
    assert client.get(f"/surat/{surat.pk}/ubah/").status_code == 403
    assert client.post(f"/surat/{surat.pk}/ubah/", data_form(kategori)).status_code == 403

    client.force_login(admin_user)
    respons = client.get(f"/surat/{surat.pk}/ubah/")
    assert respons.status_code == 200
    assert surat.nomor_surat.encode() in respons.content


def test_ubah_surat_dan_tambah_lampiran_baru(client, admin_user, buat_surat, kategori, scan_dev):
    surat = buat_surat(nomor_surat="LAMA/001", perihal="Perihal lama")
    u = buat_staging(admin_user, "tambahan.pdf", b"%PDF-1.4 tambahan")
    client.force_login(admin_user)
    respons = client.post(
        f"/surat/{surat.pk}/ubah/",
        {**data_form(kategori, nomor_surat="LAMA/001", perihal="Perihal baru"), "unggahan_ids": [str(u.id)]},
    )
    assert respons.status_code == 302
    surat.refresh_from_db()
    assert surat.perihal == "Perihal baru"
    assert surat.updated_by == admin_user
    assert surat.lampiran.count() == 1
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.UBAH_SURAT, objek_label="LAMA/001").exists()
    assert ActivityLog.objects.filter(jenis=JenisAktivitas.UNGGAH_LAMPIRAN, objek_label="LAMA/001").exists()


def test_tambah_lampiran_edit_melebihi_kuota_ditolak(client, admin_user, buat_surat, buat_lampiran, kategori, scan_dev):
    surat = buat_surat(nomor_surat="KUOTA/001")
    buat_lampiran(surat, isi=b"%PDF-1.4 " + b"x" * 14, status=StatusScan.BERSIH)  # 23 byte
    u = buat_staging(admin_user, "baru.pdf", b"%PDF-1.4 " + b"y" * 9)  # 14 byte
    client.force_login(admin_user)
    with override_settings(LAMPIRAN_MAKS_TOTAL_BYTES=30):
        respons = client.post(
            f"/surat/{surat.pk}/ubah/",
            {**data_form(kategori, nomor_surat="KUOTA/001"), "unggahan_ids": [str(u.id)]},
        )
    assert respons.status_code == 200
    assert b"Total lampiran melebihi batas 1 GB per surat." in respons.content
    assert surat.lampiran.count() == 1


def test_hapus_lampiran_admin_file_terhapus_dan_log(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat(nomor_surat="HAPLAMP/001")
    lampiran = buat_lampiran(surat, nama_asli="lama.pdf", status=StatusScan.BERSIH)
    nama_file = lampiran.file.name
    storage = lampiran.file.storage
    assert storage.exists(nama_file)

    client.force_login(admin_user)
    respons = client.post(f"/lampiran/{lampiran.pk}/hapus/")
    assert respons.status_code == 302
    assert respons.url == f"/surat/{surat.pk}/ubah/"
    assert not Lampiran.objects.filter(pk=lampiran.pk).exists()
    assert not storage.exists(nama_file)
    log = ActivityLog.objects.get(jenis=JenisAktivitas.HAPUS_LAMPIRAN)
    assert log.objek_label == "HAPLAMP/001"
    assert "lama.pdf dihapus" in log.ringkasan


def test_hapus_lampiran_non_admin_403(client, petugas_user, pimpinan_user, pengguna_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    lampiran = buat_lampiran(surat, status=StatusScan.BERSIH)
    for user in (petugas_user, pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.post(f"/lampiran/{lampiran.pk}/hapus/").status_code == 403
    assert Lampiran.objects.filter(pk=lampiran.pk).exists()


def test_template_memuat_config_unggah_dan_json_script(client, admin_user):
    client.force_login(admin_user)
    isi = client.get("/surat/tambah/").content.decode()
    assert 'id="unggahan-config"' in isi
    assert "unggahanApp" in isi
    assert "/unggahan/mulai/" in isi
    assert "__ID__" in isi
    assert 'name="unggahan_ids"' in isi
    assert "Simpan Surat &amp; Lampiran" in isi
