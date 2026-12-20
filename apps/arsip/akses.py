"""Aturan visibilitas & izin arsip surat (ditegakkan di server)."""
from apps.accounts.models import Role
from apps.arsip.konstanta import label_akses
from apps.arsip.models import Surat, TingkatAkses

SEMUA_TINGKAT = (TingkatAkses.UMUM, TingkatAkses.INTERNAL, TingkatAkses.SANGAT_RAHASIA)


def tingkat_terlihat(user) -> tuple[str, ...]:
    if user is not None and getattr(user, "is_authenticated", False):
        if user.role in (Role.ADMIN, Role.PIMPINAN):
            return SEMUA_TINGKAT
        if user.role == Role.PETUGAS:
            return (TingkatAkses.UMUM, TingkatAkses.INTERNAL)
    return (TingkatAkses.UMUM,)


def surat_terlihat_qs(user, qs=None):
    if qs is None:
        qs = Surat.objects.all()
    return qs.filter(tingkat_akses__in=tingkat_terlihat(user))


def boleh_lihat_surat(user, surat) -> bool:
    if not (user is not None and getattr(user, "is_authenticated", False)):
        return False
    if getattr(surat, "deleted_at", None) is not None:
        return False
    return surat.tingkat_akses in tingkat_terlihat(user)


def boleh_tambah_surat(user) -> bool:
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and user.role in (Role.ADMIN, Role.PETUGAS)
    )


def boleh_ubah_surat(user, surat) -> bool:
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and user.role == Role.ADMIN
    )


def boleh_kelola(user) -> bool:
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and user.role == Role.ADMIN
    )


def boleh_unduh_lampiran(user, lampiran) -> bool:
    return boleh_lihat_surat(user, lampiran.surat)


def label_pilihan_akses(user) -> list[tuple[str, str]]:
    return [(kode, label_akses(kode)) for kode in tingkat_terlihat(user)]
