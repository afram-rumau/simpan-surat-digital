import itertools
from datetime import date

import pytest

from apps.accounts.models import Role, User
from apps.arsip.models import Kategori, SumberPenerimaan, TingkatAkses


@pytest.fixture(autouse=True)
def _bersihkan_cache():
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        username="admin",
        email="admin@stkip-hermon.ac.id",
        password="rahasia123",
        nama_lengkap="Dr. Markus Wenda",
        role=Role.ADMIN,
    )


@pytest.fixture
def petugas_user(db):
    return User.objects.create_user(
        username="petugas",
        email="petugas@stkip-hermon.ac.id",
        password="rahasia123",
        nama_lengkap="Siti Rahmawati",
        role=Role.PETUGAS,
    )


@pytest.fixture
def pimpinan_user(db):
    return User.objects.create_user(
        username="pimpinan",
        email="pimpinan@stkip-hermon.ac.id",
        password="rahasia123",
        nama_lengkap="Pdt. Yonas Kogoya",
        role=Role.PIMPINAN,
    )


@pytest.fixture
def pengguna_user(db):
    return User.objects.create_user(
        username="pengguna",
        email="pengguna@stkip-hermon.ac.id",
        password="rahasia123",
        nama_lengkap="Yohanes Rumbiak",
        role=Role.PENGGUNA,
    )


@pytest.fixture
def kategori(db):
    return Kategori.objects.create(nama="Akademik", deskripsi="Edaran akademik.")


@pytest.fixture
def buat_surat(db, admin_user, kategori):
    nomor = itertools.count(1)

    def _buat(**kwargs):
        from apps.arsip.models import Surat

        data = {
            "nomor_surat": f"001/TEST/{next(nomor):03d}/2026",
            "perihal": "Perihal uji",
            "pengirim": "Pengirim uji",
            "tanggal_surat": date(2026, 12, 18),
            "tanggal_diterima": date(2026, 12, 20),
            "kategori": kategori,
            "sumber": SumberPenerimaan.EMAIL,
            "tingkat_akses": TingkatAkses.UMUM,
            "created_by": admin_user,
            "updated_by": admin_user,
        }
        data.update(kwargs)
        return Surat.objects.create(**data)

    return _buat


@pytest.fixture
def login_sebagai(client):
    def _login(user):
        client.force_login(user)
        return client

    return _login


@pytest.fixture
def scan_dev(settings, tmp_path):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    settings.DEBUG = True
    settings.SCAN_BACKEND = "dev-noop"
    settings.SCAN_INLINE = True
    return settings


@pytest.fixture
def buat_lampiran(db, tmp_path, settings):
    """Buat Lampiran dengan berkas fisik nyata di folder privat sementara."""
    import hashlib
    import os
    import uuid

    from django.utils import timezone

    from apps.arsip.models import Lampiran, StatusScan
    from apps.core.storage import private_storage

    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"

    def _buat(
        surat,
        nama_asli="Berkas.pdf",
        isi=b"%PDF-1.4 isi berkas uji",
        ekstensi="pdf",
        status=StatusScan.BERSIH,
        diunggah_oleh=None,
        mime_type=None,
        alasan="",
    ):
        user = diunggah_oleh or surat.created_by
        nama_simpan = f"lampiran/{uuid.uuid4().hex}.{ekstensi}"
        path = private_storage.path(nama_simpan)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as berkas:
            berkas.write(isi)
        mime_default = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "zip": "application/zip", "rar": "application/vnd.rar"}.get(ekstensi, "application/octet-stream")
        return Lampiran.objects.create(
            surat=surat,
            nama_asli=nama_asli,
            file=nama_simpan,
            ukuran=len(isi),
            ekstensi=ekstensi,
            mime_type=mime_type or mime_default,
            sha256=hashlib.sha256(isi).hexdigest(),
            status_scan=status,
            alasan_ditolak=alasan,
            scan_selesai_at=timezone.now() if status == StatusScan.BERSIH else None,
            diunggah_oleh=user,
        )

    return _buat
