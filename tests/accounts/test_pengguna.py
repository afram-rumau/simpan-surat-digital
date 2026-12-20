import re

import pytest
from django.contrib.auth import authenticate

from apps.accounts.models import Role, User
from apps.arsip.models import ActivityLog, JenisAktivitas

pytestmark = pytest.mark.django_db


def data_pengguna(**override):
    data = {
        "nama_lengkap": "Budi Santoso",
        "username": "budi",
        "email": "budi@stkip-hermon.ac.id",
        "role": "petugas",
        "is_active": "on",
        "kata_sandi": "Rahasia123",
    }
    data.update(override)
    return data


def test_hanya_admin_403_untuk_lain(client, petugas_user, pimpinan_user, pengguna_user, admin_user):
    for user in (petugas_user, pimpinan_user, pengguna_user):
        client.force_login(user)
        assert client.get("/pengguna/").status_code == 403
        assert client.get("/pengguna/tambah/").status_code == 403
        assert client.post("/pengguna/tambah/", data_pengguna()).status_code == 403
        assert client.get(f"/pengguna/{admin_user.pk}/ubah/").status_code == 403
        assert client.post(f"/pengguna/{admin_user.pk}/reset/").status_code == 403
        assert client.post(f"/pengguna/{admin_user.pk}/toggle/").status_code == 403
    assert not User.objects.filter(username="budi").exists()


def test_daftar_filter_peran_status_dan_cari(client, admin_user, petugas_user, pimpinan_user, pengguna_user):
    nonaktif = User.objects.create_user(
        username="nonaktif", email="nonaktif@stkip-hermon.ac.id", password="rahasia123",
        nama_lengkap="Yohanes Rumbiak", role=Role.PENGGUNA, is_active=False,
    )
    client.force_login(admin_user)
    isi = client.get("/pengguna/").content.decode()
    for nama in ["Dr. Markus Wenda", "Siti Rahmawati", "Pdt. Yonas Kogoya", "Yohanes Rumbiak"]:
        assert nama in isi

    isi = client.get("/pengguna/", {"peran": "petugas"}).content.decode()
    assert "Siti Rahmawati" in isi
    assert "Pdt. Yonas Kogoya" not in isi

    isi = client.get("/pengguna/", {"status": "nonaktif"}).content.decode()
    assert "nonaktif@stkip-hermon.ac.id" in isi
    assert "Siti Rahmawati" not in isi

    isi = client.get("/pengguna/", {"q": "Markus"}).content.decode()
    assert "Dr. Markus Wenda" in isi
    assert "Siti Rahmawati" not in isi


def test_tambah_pengguna_valid_dan_log_dan_bisa_login(client, admin_user):
    client.force_login(admin_user)
    respons = client.post("/pengguna/tambah/", data_pengguna())
    assert respons.status_code == 302
    assert respons.url == "/pengguna/"
    user = User.objects.get(username="budi")
    assert user.nama_lengkap == "Budi Santoso"
    assert user.role == Role.PETUGAS
    assert user.email == "budi@stkip-hermon.ac.id"
    assert user.is_active is True
    assert user.check_password("Rahasia123")
    log = ActivityLog.objects.get(jenis=JenisAktivitas.TAMBAH_PENGGUNA)
    assert log.objek_label == "budi"
    assert "Petugas" in log.ringkasan
    assert authenticate(username="budi", password="Rahasia123") == user


def test_tambah_username_atau_email_duplikat_ditolak(client, admin_user):
    client.force_login(admin_user)
    r1 = client.post("/pengguna/tambah/", data_pengguna(username="admin", email="lain@stkip-hermon.ac.id"))
    assert r1.status_code == 200
    assert "username" in r1.context["form"].errors

    r2 = client.post(
        "/pengguna/tambah/", data_pengguna(username="lain", email="admin@stkip-hermon.ac.id")
    )
    assert r2.status_code == 200
    assert "email" in r2.context["form"].errors
    assert not User.objects.filter(username="lain").exists()


def test_kata_sandi_kurang_8_ditolak(client, admin_user):
    client.force_login(admin_user)
    respons = client.post("/pengguna/tambah/", data_pengguna(kata_sandi="1234567"))
    assert respons.status_code == 200
    assert "kata_sandi" in respons.context["form"].errors
    assert not User.objects.filter(username="budi").exists()


def test_ubah_pengguna_dan_log(client, admin_user, petugas_user):
    client.force_login(admin_user)
    respons = client.post(
        f"/pengguna/{petugas_user.pk}/ubah/",
        {
            "nama_lengkap": "Siti Rahmawati, S.Kom.",
            "username": "petugas",
            "email": "petugas@stkip-hermon.ac.id",
            "role": "petugas",
            "is_active": "on",
        },
    )
    assert respons.status_code == 302
    petugas_user.refresh_from_db()
    assert petugas_user.nama_lengkap == "Siti Rahmawati, S.Kom."
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UBAH_PENGGUNA, objek_label="petugas")
    assert log.user == admin_user


def test_admin_tidak_bisa_nonaktifkan_diri(client, admin_user):
    client.force_login(admin_user)
    respons = client.post(
        f"/pengguna/{admin_user.pk}/ubah/",
        {
            "nama_lengkap": "Dr. Markus Wenda",
            "username": "admin",
            "email": "admin@stkip-hermon.ac.id",
            "role": "admin",
        },
    )
    assert respons.status_code == 200
    assert "is_active" in respons.context["form"].errors
    admin_user.refresh_from_db()
    assert admin_user.is_active is True


def test_admin_tidak_bisa_turunkan_diri(client, admin_user):
    client.force_login(admin_user)
    respons = client.post(
        f"/pengguna/{admin_user.pk}/ubah/",
        {
            "nama_lengkap": "Dr. Markus Wenda",
            "username": "admin",
            "email": "admin@stkip-hermon.ac.id",
            "role": "pimpinan",
            "is_active": "on",
        },
    )
    assert respons.status_code == 200
    assert "role" in respons.context["form"].errors
    admin_user.refresh_from_db()
    assert admin_user.role == Role.ADMIN


def test_admin_aktif_terakhir_dilindungi(client, admin_user):
    client.force_login(admin_user)
    respons = client.post(
        f"/pengguna/{admin_user.pk}/ubah/",
        {
            "nama_lengkap": "Dr. Markus Wenda",
            "username": "admin",
            "email": "admin@stkip-hermon.ac.id",
            "role": "petugas",
            "is_active": "on",
        },
    )
    assert respons.status_code == 200
    assert "Harus ada minimal satu Administrator aktif." in str(respons.context["form"].errors)
    admin_user.refresh_from_db()
    assert admin_user.role == Role.ADMIN
    assert admin_user.is_active is True

    r_toggle = client.post(f"/pengguna/{admin_user.pk}/toggle/", follow=True)
    assert b"tidak dapat menonaktifkan akun sendiri" in r_toggle.content
    admin_user.refresh_from_db()
    assert admin_user.is_active is True


def test_admin_lain_masih_ada_boleh_diturunkan(client, admin_user):
    admin2 = User.objects.create_user(
        username="admin2", email="admin2@stkip-hermon.ac.id", password="rahasia123",
        nama_lengkap="Admin Dua", role=Role.ADMIN,
    )
    client.force_login(admin_user)
    respons = client.post(
        f"/pengguna/{admin2.pk}/ubah/",
        {
            "nama_lengkap": "Admin Dua",
            "username": "admin2",
            "email": "admin2@stkip-hermon.ac.id",
            "role": "petugas",
            "is_active": "on",
        },
    )
    assert respons.status_code == 302
    admin2.refresh_from_db()
    assert admin2.role == Role.PETUGAS


def test_reset_sandi_menghasilkan_sandi_berfungsi_dan_log(client, admin_user, petugas_user):
    client.force_login(admin_user)
    respons = client.post(f"/pengguna/{petugas_user.pk}/reset/", follow=True)
    assert respons.status_code == 200
    isi = respons.content.decode()
    cocok = re.search(r"Kata sandi sementara untuk Siti Rahmawati: ([^\s<]+)", isi)
    assert cocok, "Pesan sandi sementara tidak ditemukan"
    sandi_baru = cocok.group(1)
    assert authenticate(username="petugas", password=sandi_baru) == petugas_user
    petugas_user.refresh_from_db()
    assert not petugas_user.check_password("rahasia123")
    log = ActivityLog.objects.get(jenis=JenisAktivitas.RESET_SANDI)
    assert log.objek_label == "petugas"
    assert sandi_baru not in log.ringkasan


def test_toggle_aktif_nonaktif_dan_log(client, admin_user, petugas_user):
    client.force_login(admin_user)
    respons = client.post(f"/pengguna/{petugas_user.pk}/toggle/")
    assert respons.status_code == 302
    petugas_user.refresh_from_db()
    assert petugas_user.is_active is False
    log = ActivityLog.objects.get(jenis=JenisAktivitas.UBAH_PENGGUNA, objek_label="petugas")
    assert "dinonaktifkan" in log.ringkasan

    client.post(f"/pengguna/{petugas_user.pk}/toggle/")
    petugas_user.refresh_from_db()
    assert petugas_user.is_active is True


def test_daftar_pagination(client, admin_user, petugas_user, pimpinan_user, pengguna_user):
    for i in range(11):
        User.objects.create_user(
            username=f"extra{i}", email=f"extra{i}@stkip-hermon.ac.id", password="rahasia123",
            nama_lengkap=f"Extra {i}", role=Role.PENGGUNA,
        )
    client.force_login(admin_user)
    isi = client.get("/pengguna/", {"per": "10"}).content.decode()
    assert "Menampilkan 1–10 dari 15" in isi
    assert "page=2" in isi
    isi2 = client.get("/pengguna/", {"per": "10", "page": 2}).content.decode()
    assert "Menampilkan 11–15 dari 15" in isi2
