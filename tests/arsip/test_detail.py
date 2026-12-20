import pytest

from apps.arsip.models import ActivityLog, JenisAktivitas, StatusScan, TingkatAkses

pytestmark = pytest.mark.django_db


def test_detail_admin_petugas_pimpinan_pengguna_sesuai_akses(
    client, admin_user, petugas_user, pimpinan_user, pengguna_user, buat_surat
):
    umum = buat_surat(tingkat_akses=TingkatAkses.UMUM, nomor_surat="UMUM/001")
    internal = buat_surat(tingkat_akses=TingkatAkses.INTERNAL, nomor_surat="INT/001")
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA, nomor_surat="RHS/001")

    client.force_login(admin_user)
    assert client.get(f"/surat/{internal.pk}/").status_code == 200
    assert client.get(f"/surat/{rahasia.pk}/").status_code == 200

    client.force_login(pimpinan_user)
    assert client.get(f"/surat/{internal.pk}/").status_code == 200
    assert client.get(f"/surat/{rahasia.pk}/").status_code == 200

    client.force_login(petugas_user)
    assert client.get(f"/surat/{internal.pk}/").status_code == 200
    assert client.get(f"/surat/{rahasia.pk}/").status_code == 404

    client.force_login(pengguna_user)
    assert client.get(f"/surat/{umum.pk}/").status_code == 200
    assert client.get(f"/surat/{internal.pk}/").status_code == 404
    assert client.get(f"/surat/{rahasia.pk}/").status_code == 404


def test_detail_menampilkan_metadata_dan_lampiran(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat(
        nomor_surat="048/YPK-HT/XII/2026",
        perihal="Rencana Anggaran Belanja Kampus 2027",
        pengirim="Yayasan Hermon",
        lokasi_fisik="Lemari B2 — Rak 04 — Map Hijau",
        deskripsi="Catatan penting",
    )
    buat_lampiran(surat, nama_asli="Surat_Pengantar_RAB.pdf", status=StatusScan.BERSIH)
    buat_lampiran(surat, nama_asli="Lampiran_Teknis.zip", ekstensi="zip", status=StatusScan.MENUNGGU)

    client.force_login(admin_user)
    respons = client.get(f"/surat/{surat.pk}/")
    assert respons.status_code == 200
    isi = respons.content.decode()
    for teks in [
        "048/YPK-HT/XII/2026",
        "Rencana Anggaran Belanja Kampus 2027",
        "Yayasan Hermon",
        "Lemari B2 — Rak 04 — Map Hijau",
        "Surat_Pengantar_RAB.pdf",
        "Lampiran_Teknis.zip",
        "Bersih",
        "Metadata Surat",
        "Informasi Audit",
        "Daftar Lampiran",
        "Dr. Markus Wenda (Administrator)",
    ]:
        assert teks in isi


def test_detail_tombol_edit_hapus_hanya_admin(client, admin_user, petugas_user, buat_surat):
    surat = buat_surat(tingkat_akses=TingkatAkses.INTERNAL)

    client.force_login(admin_user)
    isi_admin = client.get(f"/surat/{surat.pk}/").content.decode()
    assert f"/surat/{surat.pk}/ubah/" in isi_admin
    assert "Hapus (Soft Delete)" in isi_admin

    client.force_login(petugas_user)
    isi_petugas = client.get(f"/surat/{surat.pk}/").content.decode()
    assert f"/surat/{surat.pk}/ubah/" not in isi_petugas
    assert "Hapus (Soft Delete)" not in isi_petugas


def test_detail_rahasia_menulis_log_buka_rahasia(client, admin_user, pimpinan_user, buat_surat):
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA, nomor_surat="RHS/001")
    client.force_login(pimpinan_user)
    assert client.get(f"/surat/{rahasia.pk}/").status_code == 200
    log = ActivityLog.objects.get(jenis=JenisAktivitas.BUKA_RAHASIA, objek_label="RHS/001")
    assert log.user == pimpinan_user

    umum = buat_surat(tingkat_akses=TingkatAkses.UMUM, nomor_surat="UMUM/001")
    client.force_login(admin_user)
    assert client.get(f"/surat/{umum.pk}/").status_code == 200
    assert not ActivityLog.objects.filter(jenis=JenisAktivitas.BUKA_RAHASIA, objek_label="UMUM/001").exists()


def test_detail_surat_terhapus_404(client, admin_user, buat_surat):
    surat = buat_surat()
    surat.hapus_lunak(admin_user)
    client.force_login(admin_user)
    assert client.get(f"/surat/{surat.pk}/").status_code == 404


def test_detail_anonim_redirect_login(client, buat_surat):
    surat = buat_surat()
    respons = client.get(f"/surat/{surat.pk}/")
    assert respons.status_code == 302
    assert respons.url.startswith("/masuk/?next=")
