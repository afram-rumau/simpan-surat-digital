import pytest
from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db


def test_user_email_unik_case_insensitive():
    User.objects.create_user(username="a", email="Siti@stkip-hermon.ac.id", password="rahasia123")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create_user(username="b", email="siti@stkip-hermon.ac.id", password="rahasia123")


def test_user_role_default_pengguna():
    user = User.objects.create_user(username="x", email="x@example.com", password="rahasia123")
    assert user.role == Role.PENGGUNA
    assert user.is_pengguna is True
    assert user.is_admin is False


def test_inisial_nama():
    assert User(username="m", nama_lengkap="Dr. Markus Wenda").inisial == "DM"
    assert User(username="s", nama_lengkap="Siti Rahmawati").inisial == "SR"
    assert User(username="yohanes", nama_lengkap="").inisial == "YO"


def test_nama_tampil_dan_peran_label():
    user = User(username="s", nama_lengkap="Siti Rahmawati", role=Role.PETUGAS)
    assert user.nama_tampil == "Siti Rahmawati"
    assert user.peran_label == "Petugas"
    user2 = User(username="tanpa_nama", nama_lengkap="", role=Role.PIMPINAN)
    assert user2.nama_tampil == "tanpa_nama"
    assert user2.peran_label == "Pimpinan"


def test_backend_login_username_dan_email_case_insensitive():
    user = User.objects.create_user(username="siti", email="siti@stkip-hermon.ac.id", password="rahasia123")
    assert authenticate(username="siti", password="rahasia123") == user
    assert authenticate(username="SITI", password="rahasia123") == user
    assert authenticate(username="Siti@STKIP-Hermon.ac.id", password="rahasia123") == user
    assert authenticate(username="siti", password="salah") is None
    assert authenticate(username="tidakada", password="rahasia123") is None


def test_backend_tolak_nonaktif():
    User.objects.create_user(username="non", email="non@example.com", password="rahasia123", is_active=False)
    assert authenticate(username="non", password="rahasia123") is None
    assert authenticate(username="non@example.com", password="rahasia123") is None
