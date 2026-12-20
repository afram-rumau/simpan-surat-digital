import pytest

from apps.arsip.models import ActivityLog, JenisAktivitas, StatusScan, TingkatAkses

pytestmark = pytest.mark.django_db


def test_unduh_hanya_status_bersih(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    client.force_login(admin_user)
    for status in (StatusScan.MENUNGGU, StatusScan.MEMINDAI, StatusScan.DITOLAK):
        lampiran = buat_lampiran(surat, status=status)
        respons = client.get(f"/lampiran/{lampiran.pk}/unduh/")
        assert respons.status_code == 409

    isi = b"%PDF-1.4 konten unduhan uji"
    bersih = buat_lampiran(surat, status=StatusScan.BERSIH, isi=isi)
    respons = client.get(f"/lampiran/{bersih.pk}/unduh/")
    assert respons.status_code == 200
    assert respons["Content-Type"] == "application/octet-stream"
    assert respons["Content-Disposition"].startswith("attachment;")
    assert respons["X-Content-Type-Options"] == "nosniff"
    assert b"".join(respons.streaming_content) == isi


def test_unduh_izin_peran(client, admin_user, petugas_user, pimpinan_user, pengguna_user, buat_surat, buat_lampiran):
    internal = buat_surat(tingkat_akses=TingkatAkses.INTERNAL)
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA)
    lamp_internal = buat_lampiran(internal, status=StatusScan.BERSIH)
    lamp_rahasia = buat_lampiran(rahasia, status=StatusScan.BERSIH)

    client.force_login(pengguna_user)
    assert client.get(f"/lampiran/{lamp_internal.pk}/unduh/").status_code == 404
    assert client.get(f"/lampiran/{lamp_rahasia.pk}/unduh/").status_code == 404

    client.force_login(petugas_user)
    assert client.get(f"/lampiran/{lamp_internal.pk}/unduh/").status_code == 200
    assert client.get(f"/lampiran/{lamp_rahasia.pk}/unduh/").status_code == 404

    client.force_login(pimpinan_user)
    assert client.get(f"/lampiran/{lamp_rahasia.pk}/unduh/").status_code == 200

    client.force_login(admin_user)
    assert client.get(f"/lampiran/{lamp_rahasia.pk}/unduh/").status_code == 200


def test_unduh_log_dan_ringkasan_rahasia(client, admin_user, buat_surat, buat_lampiran):
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA, nomor_surat="RHS/009")
    lampiran = buat_lampiran(rahasia, status=StatusScan.BERSIH, ekstensi="pdf")
    client.force_login(admin_user)
    assert client.get(f"/lampiran/{lampiran.pk}/unduh/").status_code == 200
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UNDUH_BERKAS, objek_label="RHS/009")
    assert log.user == admin_user
    assert "PDF" in log.ringkasan
    assert "Status: Bersih" in log.ringkasan
    assert "Akses Sangat Rahasia" in log.ringkasan


def test_unduh_surat_terhapus_404(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    lampiran = buat_lampiran(surat, status=StatusScan.BERSIH)
    surat.hapus_lunak(admin_user)
    client.force_login(admin_user)
    assert client.get(f"/lampiran/{lampiran.pk}/unduh/").status_code == 404


def test_unduh_content_disposition_aman(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    lampiran = buat_lampiran(surat, nama_asli="../../evil nama.pdf", status=StatusScan.BERSIH)
    client.force_login(admin_user)
    respons = client.get(f"/lampiran/{lampiran.pk}/unduh/")
    assert respons.status_code == 200
    disposition = respons["Content-Disposition"]
    assert ".." not in disposition
    assert "evil" in disposition


def test_pratinjau_pdf_dan_gambar_inline(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    isi_pdf = b"%PDF-1.4 pratinjau"
    pdf = buat_lampiran(surat, nama_asli="a.pdf", ekstensi="pdf", isi=isi_pdf, status=StatusScan.BERSIH)
    png = buat_lampiran(
        surat, nama_asli="foto.png", ekstensi="png", isi=b"\x89PNG\r\n\x1a\nDATA", status=StatusScan.BERSIH
    )
    client.force_login(admin_user)

    r_pdf = client.get(f"/lampiran/{pdf.pk}/pratinjau/")
    assert r_pdf.status_code == 200
    assert r_pdf["Content-Type"] == "application/pdf"
    assert r_pdf["Content-Disposition"].startswith("inline;")
    assert r_pdf["X-Content-Type-Options"] == "nosniff"
    assert b"".join(r_pdf.streaming_content) == isi_pdf

    r_png = client.get(f"/lampiran/{png.pk}/pratinjau/")
    assert r_png.status_code == 200
    assert r_png["Content-Type"] == "image/png"
    assert r_png["Content-Disposition"].startswith("inline;")


def test_pratinjau_karantina_409_dan_tipe_lain_415(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    zip_bersih = buat_lampiran(surat, nama_asli="arsip.zip", ekstensi="zip", isi=b"PK\x03\x04abc", status=StatusScan.BERSIH)
    pdf_karantina = buat_lampiran(surat, ekstensi="pdf", status=StatusScan.MENUNGGU)
    client.force_login(admin_user)
    assert client.get(f"/lampiran/{zip_bersih.pk}/pratinjau/").status_code == 415
    assert client.get(f"/lampiran/{pdf_karantina.pk}/pratinjau/").status_code == 409


def test_pratinjau_range_206_dan_416(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat()
    isi = b"0123456789" * 10  # 100 byte
    lampiran = buat_lampiran(surat, ekstensi="pdf", isi=isi, status=StatusScan.BERSIH)
    client.force_login(admin_user)

    r = client.get(f"/lampiran/{lampiran.pk}/pratinjau/", HTTP_RANGE="bytes=10-19")
    assert r.status_code == 206
    assert r["Content-Range"] == "bytes 10-19/100"
    assert r["Accept-Ranges"] == "bytes"
    assert r["Content-Length"] == "10"
    assert b"".join(r.streaming_content) == isi[10:20]

    r2 = client.get(f"/lampiran/{lampiran.pk}/pratinjau/", HTTP_RANGE="bytes=90-")
    assert r2.status_code == 206
    assert r2["Content-Range"] == "bytes 90-99/100"
    assert b"".join(r2.streaming_content) == isi[90:]

    assert client.get(f"/lampiran/{lampiran.pk}/pratinjau/", HTTP_RANGE="bytes=200-300").status_code == 416
    assert client.get(f"/lampiran/{lampiran.pk}/pratinjau/", HTTP_RANGE="abc").status_code == 416


def test_pratinjau_rahasia_log(client, pimpinan_user, buat_surat, buat_lampiran):
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA, nomor_surat="RHS/010")
    lampiran = buat_lampiran(rahasia, status=StatusScan.BERSIH)
    client.force_login(pimpinan_user)
    assert client.get(f"/lampiran/{lampiran.pk}/pratinjau/").status_code == 200
    assert ActivityLog.objects.filter(
        jenis=JenisAktivitas.BUKA_RAHASIA, user=pimpinan_user, objek_label="RHS/010", ringkasan__icontains="pratinjau"
    ).exists()
