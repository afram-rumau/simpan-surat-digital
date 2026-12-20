"""Filter template UI: format angka, tanggal Indonesia, ukuran berkas, label."""
from datetime import datetime

from django import template
from django.utils import timezone

from apps.arsip import konstanta

register = template.Library()

BULAN_SINGKAT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
_WARNA_AKSES = {"umum": "badge-umum", "internal": "badge-internal", "sangat_rahasia": "badge-rahasia"}


@register.filter
def angka(nilai):
    try:
        return f"{int(nilai):,}".replace(",", ".")
    except (TypeError, ValueError):
        return nilai


@register.filter
def ukuran_berkas(nilai):
    try:
        n = float(nilai or 0)
    except (TypeError, ValueError):
        return "0 B"
    satuan = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while n >= 1024 and i < len(satuan) - 1:
        n /= 1024.0
        i += 1
    if i == 0:
        return f"{int(round(n))} B"
    return f"{n:.1f}".replace(".", ",") + f" {satuan[i]}"


def _lokal(nilai):
    if isinstance(nilai, datetime) and timezone.is_aware(nilai):
        return timezone.localtime(nilai)
    return nilai


@register.filter
def tgl(nilai):
    if not nilai:
        return "-"
    if isinstance(nilai, datetime):
        nilai = _lokal(nilai).date()
    if not hasattr(nilai, "month"):
        return nilai
    return f"{nilai.day:02d} {BULAN_SINGKAT[nilai.month - 1]} {nilai.year}"


@register.filter
def tgl_waktu(nilai):
    if not nilai:
        return "-"
    if not isinstance(nilai, datetime):
        return nilai
    lokal = _lokal(nilai)
    return (
        f"{lokal.day:02d} {BULAN_SINGKAT[lokal.month - 1]} {lokal.year}, "
        f"{lokal.hour:02d}:{lokal.minute:02d} WIT"
    )


@register.filter
def tgl_waktu_detik(nilai):
    if not nilai:
        return "-"
    if not isinstance(nilai, datetime):
        return nilai
    lokal = _lokal(nilai)
    return (
        f"{lokal.year:04d}-{lokal.month:02d}-{lokal.day:02d} "
        f"{lokal.hour:02d}:{lokal.minute:02d}:{lokal.second:02d}"
    )


@register.filter
def persen(nilai):
    try:
        n = float(nilai or 0)
    except (TypeError, ValueError):
        n = 0.0
    return f"{n:.1f}".replace(".", ",") + "%"


@register.filter
def persen_lebar(nilai):
    try:
        n = float(nilai or 0)
    except (TypeError, ValueError):
        n = 0.0
    n = max(0.0, min(100.0, n))
    return f"{n:.1f}%"


@register.filter
def warna_akses(tingkat):
    return _WARNA_AKSES.get(tingkat, "badge-netral")


_WARNA_JENIS = {
    "LOGIN_SUKSES": "badge-sukses",
    "LOGIN_GOOGLE": "badge-sukses",
    "PULIHKAN_SURAT": "badge-sukses",
    "TAMBAH_SURAT": "badge-sukses",
    "TAMBAH_KATEGORI": "badge-sukses",
    "TAMBAH_PENGGUNA": "badge-sukses",
    "UBAH_BRANDING": "badge-sukses",
    "LOGIN_GAGAL": "badge-error",
    "TOLAK_BERKAS": "badge-error",
    "SOFT_DELETE": "badge-error",
    "HAPUS_LAMPIRAN": "badge-error",
    "HAPUS_KATEGORI": "badge-error",
    "RESET_SANDI": "badge-error",
    "UNDUH_BERKAS": "badge-warning",
    "UBAH_SURAT": "badge-warning",
    "UBAH_KATEGORI": "badge-warning",
    "UBAH_PENGGUNA": "badge-warning",
    "UBAH_PENGATURAN": "badge-warning",
    "LOGOUT": "badge-warning",
    "UNGGAH_LAMPIRAN": "badge-info",
    "BUKA_RAHASIA": "badge-info",
}


@register.filter
def warna_jenis(jenis):
    return _WARNA_JENIS.get(jenis, "badge-info")


@register.filter
def label_akses(kode):
    return konstanta.label_akses(kode)


@register.filter
def label_sumber(kode):
    return konstanta.label_sumber(kode)


@register.filter
def label_status(kode):
    return konstanta.label_status(kode)


@register.filter
def inisial_nama(nama):
    kata = [k for k in (nama or "").split() if any(c.isalpha() for c in k)]
    if len(kata) >= 2:
        return (kata[0][0] + kata[1][0]).upper()
    if kata:
        return kata[0][:2].upper()
    return "??"
