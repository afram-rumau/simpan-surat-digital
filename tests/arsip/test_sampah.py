import pytest

from apps.arsip.models import ActivityLog, JenisAktivitas, StatusScan, Surat

pytestmark = pytest.mark.django_db


def test_hapus_hanya_admin_dan_post(client, admin_user, petugas_user, pimpinan_user, buat_surat):
    surat = buat_surat(nomor_surat="HAPUS/001")

    client.force_login(petugas_user)
    assert client.post(f"/surat/{surat.pk}/hapus/").status_code == 403
    client.force_login(pimpinan_user)
    assert client.post(f"/surat/{surat.pk}/hapus/").status_code == 403
    client.force_login(admin_user)
    assert client.get(f"/surat/{surat.pk}/hapus/").status_code == 405
    assert Surat.objects.filter(pk=surat.pk).exists()

    respons = client.post(f"/surat/{surat.pk}/hapus/")
    assert respons.status_code == 302
    assert respons.url == "/surat/"
    assert not Surat.objects.filter(pk=surat.pk).exists()
    assert Surat.all_objects.filter(pk=surat.pk, deleted_by=admin_user).exists()


def test_hapus_menyembunyikan_dari_daftar_detail_unduh(client, admin_user, buat_surat, buat_lampiran):
    surat = buat_surat(nomor_surat="HIDDEN/001")
    lampiran = buat_lampiran(surat, status=StatusScan.BERSIH)
    client.force_login(admin_user)
    client.post(f"/surat/{surat.pk}/hapus/")

    assert "HIDDEN/001" not in client.get("/surat/").content.decode()
    assert client.get(f"/surat/{surat.pk}/").status_code == 404
    assert client.get(f"/lampiran/{lampiran.pk}/unduh/").status_code == 404
    assert client.get(f"/lampiran/{lampiran.pk}/pratinjau/").status_code == 404


def test_sampah_dan_pulihkan_admin(client, admin_user, buat_surat):
    surat = buat_surat(nomor_surat="TRASH/001", perihal="Draf duplikat")
    surat.hapus_lunak(admin_user)

    client.force_login(admin_user)
    isi = client.get("/sampah/").content.decode()
    assert "Kotak Sampah" in isi
    assert "TRASH/001" in isi
    assert "Draf duplikat" in isi
    assert "Dr. Markus Wenda" in isi
    assert f"/sampah/{surat.pk}/pulihkan/" in isi
    assert "Pulihkan" in isi

    respons = client.post(f"/sampah/{surat.pk}/pulihkan/")
    assert respons.status_code == 302
    assert respons.url == "/sampah/"
    assert Surat.objects.filter(pk=surat.pk).exists()
    assert "TRASH/001" in client.get("/surat/").content.decode()


def test_sampah_dan_pulihkan_bukan_admin_403(client, petugas_user, pimpinan_user, pengguna_user, admin_user, buat_surat):
    surat = buat_surat()
    surat.hapus_lunak(admin_user)
    for user in (petugas_user, pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.get("/sampah/").status_code == 403
        assert client.post(f"/sampah/{surat.pk}/pulihkan/").status_code == 403
    assert not Surat.objects.filter(pk=surat.pk).exists()


def test_pulihkan_tidak_ada_atau_tidak_terhapus_404(client, admin_user, buat_surat):
    aktif = buat_surat()
    client.force_login(admin_user)
    assert client.post(f"/sampah/{aktif.pk}/pulihkan/").status_code == 404
    assert client.post("/sampah/999999/pulihkan/").status_code == 404


def test_log_soft_delete_dan_pulihkan(client, admin_user, buat_surat):
    surat = buat_surat(nomor_surat="LOG/001")
    client.force_login(admin_user)
    client.post(f"/surat/{surat.pk}/hapus/")
    log_hapus = ActivityLog.objects.get(jenis=JenisAktivitas.SOFT_DELETE, objek_label="LOG/001")
    assert log_hapus.user == admin_user
    assert log_hapus.ringkasan == "Dipindahkan ke Kotak Sampah"

    client.post(f"/sampah/{surat.pk}/pulihkan/")
    log_pulih = ActivityLog.objects.get(jenis=JenisAktivitas.PULIHKAN_SURAT, objek_label="LOG/001")
    assert log_pulih.user == admin_user
    assert log_pulih.ringkasan == "Dipulihkan dari Kotak Sampah"


def test_sampah_pagination(client, admin_user, buat_surat):
    for i in range(12):
        s = buat_surat(nomor_surat=f"DEL/{i:02d}/2026")
        s.hapus_lunak(admin_user)
    client.force_login(admin_user)
    isi = client.get("/sampah/", {"per": "10"}).content.decode()
    assert "Menampilkan 1–10 dari 12" in isi
    assert "page=2" in isi
    isi2 = client.get("/sampah/", {"per": "10", "page": 2}).content.decode()
    assert "Menampilkan 11–12 dari 12" in isi2
