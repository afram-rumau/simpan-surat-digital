import uuid
from datetime import timedelta

import pytest
from django.db.models import ProtectedError
from django.utils import timezone

from apps.arsip.models import (
    ActivityLog,
    AppendOnlyError,
    JenisAktivitas,
    Kategori,
    Lampiran,
    StatusScan,
    StatusUnggahan,
    Surat,
    UnggahanSementara,
)

pytestmark = pytest.mark.django_db


def test_surat_soft_delete_manager(admin_user, buat_surat):
    surat = buat_surat()
    assert Surat.objects.filter(pk=surat.pk).exists()

    surat.hapus_lunak(admin_user)
    assert not Surat.objects.filter(pk=surat.pk).exists()
    assert Surat.all_objects.filter(pk=surat.pk).exists()
    dihapus = Surat.all_objects.get(pk=surat.pk)
    assert dihapus.deleted_by == admin_user
    assert dihapus.deleted_at is not None

    dihapus.pulihkan()
    assert Surat.objects.filter(pk=surat.pk).exists()
    segar = Surat.objects.get(pk=surat.pk)
    assert segar.deleted_at is None
    assert segar.deleted_by is None


def test_kategori_protect_dari_hapus_saat_dipakai(kategori, buat_surat):
    buat_surat(kategori=kategori)
    with pytest.raises(ProtectedError):
        kategori.delete()


def test_activitylog_append_only(admin_user):
    log = ActivityLog.objects.create(
        user=admin_user,
        username_snapshot=admin_user.username,
        nama_snapshot=admin_user.nama_lengkap,
        peran_snapshot=admin_user.role,
        jenis=JenisAktivitas.LOGIN_SUKSES,
        objek_tipe="surat",
        objek_id="1",
        objek_label="001/TEST/2026",
        ringkasan="Masuk",
    )
    assert log.pk is not None

    log.ringkasan = "Diubah"
    with pytest.raises(AppendOnlyError):
        log.save()

    with pytest.raises(AppendOnlyError):
        log.delete()

    with pytest.raises(AppendOnlyError):
        ActivityLog.objects.filter(pk=log.pk).update(ringkasan="Diubah")

    with pytest.raises(AppendOnlyError):
        ActivityLog.objects.filter(pk=log.pk).delete()

    log.refresh_from_db()
    assert log.ringkasan == "Masuk"


def test_unggahan_id_uuid_dan_kedaluwarsa_default(admin_user):
    u = UnggahanSementara.objects.create(
        pengguna=admin_user,
        nama_asli="a.pdf",
        ukuran_diklaim=10,
        ekstensi="pdf",
        mime_type="application/pdf",
    )
    assert isinstance(u.id, uuid.UUID)
    assert u.status == StatusUnggahan.MENGUNGGAH
    assert u.kedaluwarsa_pada > timezone.now() + timedelta(hours=23)
    assert u.kedaluwarsa_pada < timezone.now() + timedelta(hours=25)
    assert u.scan_percobaan == 0


def test_lampiran_boleh_diunduh(buat_surat, admin_user):
    surat = buat_surat()
    dasar = dict(
        surat=surat,
        nama_asli="a.pdf",
        ukuran=10,
        ekstensi="pdf",
        mime_type="application/pdf",
        diunggah_oleh=admin_user,
    )
    bersih = Lampiran.objects.create(status_scan=StatusScan.BERSIH, **dasar)
    menunggu = Lampiran.objects.create(status_scan=StatusScan.MENUNGGU, **dasar)
    ditolak = Lampiran.objects.create(status_scan=StatusScan.DITOLAK, **dasar)
    assert bersih.boleh_diunduh is True
    assert menunggu.boleh_diunduh is False
    assert ditolak.boleh_diunduh is False


def test_jenis_aktivitas_lengkap():
    nilai = {k for k, _ in JenisAktivitas.choices}
    for kode in [
        "LOGIN_SUKSES",
        "LOGIN_GAGAL",
        "LOGIN_GOOGLE",
        "LOGOUT",
        "TAMBAH_SURAT",
        "UBAH_SURAT",
        "SOFT_DELETE",
        "PULIHKAN_SURAT",
        "UNGGAH_LAMPIRAN",
        "HAPUS_LAMPIRAN",
        "TOLAK_BERKAS",
        "UNDUH_BERKAS",
        "BUKA_RAHASIA",
        "TAMBAH_KATEGORI",
        "UBAH_KATEGORI",
        "HAPUS_KATEGORI",
        "TAMBAH_PENGGUNA",
        "UBAH_PENGGUNA",
        "RESET_SANDI",
        "UBAH_BRANDING",
        "UBAH_PENGATURAN",
    ]:
        assert kode in nilai
