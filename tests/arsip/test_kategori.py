import pytest

from apps.arsip.models import ActivityLog, JenisAktivitas, Kategori

pytestmark = pytest.mark.django_db


def test_kategori_hanya_admin(client, petugas_user, pimpinan_user, pengguna_user, kategori):
    for user in (petugas_user, pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.get("/kategori/").status_code == 403
        assert client.get("/kategori/tambah/").status_code == 403
        assert client.post("/kategori/tambah/", {"nama": "Baru", "deskripsi": ""}).status_code == 403
        assert client.get(f"/kategori/{kategori.pk}/ubah/").status_code == 403
        assert client.post(f"/kategori/{kategori.pk}/ubah/", {"nama": "X"}).status_code == 403
        assert client.post(f"/kategori/{kategori.pk}/hapus/").status_code == 403
    assert Kategori.objects.filter(pk=kategori.pk, nama="Akademik").exists()


def test_tambah_kategori_dan_log(client, admin_user):
    client.force_login(admin_user)
    respons = client.post("/kategori/tambah/", {"nama": "Keuangan & Aset", "deskripsi": "RAB yayasan."})
    assert respons.status_code == 302
    assert respons.url == "/kategori/"
    kat = Kategori.objects.get(nama="Keuangan & Aset")
    assert kat.deskripsi == "RAB yayasan."
    log = ActivityLog.objects.get(jenis=JenisAktivitas.TAMBAH_KATEGORI)
    assert log.user == admin_user
    assert log.objek_label == "Keuangan & Aset"
    assert log.objek_id == str(kat.pk)


def test_nama_kategori_unik_ditolak(client, admin_user, kategori):
    client.force_login(admin_user)
    respons = client.post("/kategori/tambah/", {"nama": "Akademik", "deskripsi": "Duplikat"})
    assert respons.status_code == 200
    assert "nama" in respons.context["form"].errors
    assert Kategori.objects.filter(nama="Akademik").count() == 1


def test_ubah_kategori_dan_log(client, admin_user, kategori):
    client.force_login(admin_user)
    respons = client.post(
        f"/kategori/{kategori.pk}/ubah/", {"nama": "Akademik & Kemahasiswaan", "deskripsi": "Baru"}
    )
    assert respons.status_code == 302
    assert respons.url == "/kategori/"
    kategori.refresh_from_db()
    assert kategori.nama == "Akademik & Kemahasiswaan"
    assert kategori.deskripsi == "Baru"
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UBAH_KATEGORI)
    assert log.objek_label == "Akademik & Kemahasiswaan"


def test_hapus_kategori_kosong_dan_log(client, admin_user):
    kosong = Kategori.objects.create(nama="Kosong")
    client.force_login(admin_user)
    respons = client.post(f"/kategori/{kosong.pk}/hapus/")
    assert respons.status_code == 302
    assert respons.url == "/kategori/"
    assert not Kategori.objects.filter(pk=kosong.pk).exists()
    log = ActivityLog.objects.get(jenis=JenisAktivitas.HAPUS_KATEGORI)
    assert log.objek_label == "Kosong"


def test_hapus_ditolak_bila_dipakai_surat_aktif_atau_terhapus(client, admin_user, kategori, buat_surat):
    surat = buat_surat(kategori=kategori)
    client.force_login(admin_user)
    respons = client.post(f"/kategori/{kategori.pk}/hapus/", follow=True)
    assert respons.status_code == 200
    assert Kategori.objects.filter(pk=kategori.pk).exists()
    assert b"tidak dapat dihapus" in respons.content

    surat.hapus_lunak(admin_user)
    respons2 = client.post(f"/kategori/{kategori.pk}/hapus/", follow=True)
    assert b"tidak dapat dihapus" in respons2.content
    assert Kategori.objects.filter(pk=kategori.pk).exists()


def test_total_surat_tidak_menghitung_terhapus(client, admin_user, kategori, buat_surat):
    aktif = buat_surat(kategori=kategori)
    terhapus = buat_surat(kategori=kategori)
    terhapus.hapus_lunak(admin_user)
    client.force_login(admin_user)
    isi = client.get("/kategori/").content.decode()
    assert "Akademik" in isi
    assert "1 surat" in isi
    assert "2 surat" not in isi
    assert "/kategori/tambah/" in isi


def test_cari_kategori(client, admin_user, kategori):
    Kategori.objects.create(nama="Keuangan & Aset", deskripsi="RAB")
    client.force_login(admin_user)
    isi = client.get("/kategori/", {"q": "Keu"}).content.decode()
    assert "Keuangan &amp; Aset" in isi
    assert "Akademik" not in isi


def test_form_kategori_tampil_dan_ubah(client, admin_user, kategori):
    client.force_login(admin_user)
    isi = client.get("/kategori/tambah/").content.decode()
    assert "Tambah / Ubah Kategori" in isi or "Tambah Kategori" in isi
    assert "Simpan Kategori" in isi
    isi_ubah = client.get(f"/kategori/{kategori.pk}/ubah/").content.decode()
    assert "Akademik" in isi_ubah
