import pytest

from apps.arsip.akses import (
    boleh_kelola,
    boleh_lihat_surat,
    boleh_tambah_surat,
    boleh_ubah_surat,
    boleh_unduh_lampiran,
    surat_terlihat_qs,
    tingkat_terlihat,
)
from apps.arsip.models import Lampiran, StatusScan, TingkatAkses

pytestmark = pytest.mark.django_db

SEMUA = {TingkatAkses.UMUM, TingkatAkses.INTERNAL, TingkatAkses.SANGAT_RAHASIA}


def test_tingkat_terlihat_per_peran(admin_user, petugas_user, pimpinan_user, pengguna_user):
    assert set(tingkat_terlihat(admin_user)) == SEMUA
    assert set(tingkat_terlihat(pimpinan_user)) == SEMUA
    assert set(tingkat_terlihat(petugas_user)) == {TingkatAkses.UMUM, TingkatAkses.INTERNAL}
    assert set(tingkat_terlihat(pengguna_user)) == {TingkatAkses.UMUM}
    assert set(tingkat_terlihat(None)) == {TingkatAkses.UMUM}


def test_surat_terlihat_qs_per_peran(admin_user, petugas_user, pimpinan_user, pengguna_user, buat_surat):
    umum = buat_surat(tingkat_akses=TingkatAkses.UMUM)
    internal = buat_surat(tingkat_akses=TingkatAkses.INTERNAL)
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA)
    terhapus = buat_surat(tingkat_akses=TingkatAkses.UMUM)
    terhapus.hapus_lunak(admin_user)

    assert set(surat_terlihat_qs(admin_user)) == {umum, internal, rahasia}
    assert set(surat_terlihat_qs(pimpinan_user)) == {umum, internal, rahasia}
    assert set(surat_terlihat_qs(petugas_user)) == {umum, internal}
    assert set(surat_terlihat_qs(pengguna_user)) == {umum}


def test_boleh_fungsi_per_peran(admin_user, petugas_user, pimpinan_user, pengguna_user, buat_surat):
    umum = buat_surat(tingkat_akses=TingkatAkses.UMUM)
    rahasia = buat_surat(tingkat_akses=TingkatAkses.SANGAT_RAHASIA)

    assert boleh_lihat_surat(admin_user, rahasia) is True
    assert boleh_lihat_surat(pimpinan_user, rahasia) is True
    assert boleh_lihat_surat(petugas_user, rahasia) is False
    assert boleh_lihat_surat(pengguna_user, rahasia) is False
    assert boleh_lihat_surat(pengguna_user, umum) is True
    assert boleh_lihat_surat(None, umum) is False

    assert boleh_tambah_surat(admin_user) is True
    assert boleh_tambah_surat(petugas_user) is True
    assert boleh_tambah_surat(pimpinan_user) is False
    assert boleh_tambah_surat(pengguna_user) is False

    assert boleh_ubah_surat(admin_user, umum) is True
    assert boleh_ubah_surat(petugas_user, umum) is False
    assert boleh_ubah_surat(pimpinan_user, umum) is False

    assert boleh_kelola(admin_user) is True
    assert boleh_kelola(petugas_user) is False
    assert boleh_kelola(pimpinan_user) is False

    terhapus = buat_surat(tingkat_akses=TingkatAkses.UMUM)
    terhapus.hapus_lunak(admin_user)
    assert boleh_lihat_surat(admin_user, terhapus) is False

    lampiran_rahasia = Lampiran.objects.create(
        surat=rahasia, nama_asli="a.pdf", ukuran=10, ekstensi="pdf",
        mime_type="application/pdf", status_scan=StatusScan.BERSIH, diunggah_oleh=admin_user,
    )
    assert boleh_unduh_lampiran(admin_user, lampiran_rahasia) is True
    assert boleh_unduh_lampiran(petugas_user, lampiran_rahasia) is False
    assert boleh_unduh_lampiran(pengguna_user, lampiran_rahasia) is False
