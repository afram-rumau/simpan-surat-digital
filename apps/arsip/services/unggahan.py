"""Layanan unggah bertahap (chunked), staging, validasi isi, dan konversi ke Lampiran."""
import hashlib
import mimetypes
import os
import shutil
import uuid
import zipfile
from datetime import timedelta

import rarfile
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from PIL import Image

from apps.arsip.konstanta import EKSTENSI_DIIZINKAN, nama_berkas_aman
from apps.arsip.models import (
    Lampiran,
    StatusUnggahan,
    UnggahanSementara,
)
from apps.arsip.services import scan as layanan_scan
from apps.core.storage import private_storage


class ValidasiUnggahan(Exception):
    """Kesalahan validasi unggahan yang aman ditampilkan ke pengguna."""


def nama_aman(nama_asli: str) -> str:
    return nama_berkas_aman(nama_asli)


def ekstensi_dari(nama: str) -> str:
    _, titik, ekstensi = (nama or "").rpartition(".")
    return ekstensi.lower() if titik else ""


def total_terpakai(user, surat=None) -> int:
    """Total byte lampiran milik surat + seluruh staging aktif milik pengguna."""
    now = timezone.now()
    staging = (
        UnggahanSementara.objects.filter(pengguna=user, kedaluwarsa_pada__gt=now)
        .exclude(status=StatusUnggahan.DITOLAK)
        .aggregate(total=Sum("ukuran_diklaim"))["total"]
        or 0
    )
    lama = 0
    if surat is not None:
        lama = Lampiran.objects.filter(surat=surat).aggregate(total=Sum("ukuran"))["total"] or 0
    return int(staging) + int(lama)


def mulai_unggahan(user, nama_asli: str, ukuran, surat=None) -> UnggahanSementara:
    nama = nama_aman(nama_asli)
    ekstensi = ekstensi_dari(nama)
    if ekstensi not in EKSTENSI_DIIZINKAN:
        raise ValidasiUnggahan("Format berkas tidak diizinkan.")
    try:
        ukuran = int(ukuran)
    except (TypeError, ValueError):
        raise ValidasiUnggahan("Ukuran berkas tidak valid.")
    if ukuran <= 0:
        raise ValidasiUnggahan("Ukuran berkas tidak valid.")

    maks = int(settings.LAMPIRAN_MAKS_TOTAL_BYTES)
    if ukuran > maks:
        raise ValidasiUnggahan("Berkas melebihi batas total 1 GB per surat.")
    if total_terpakai(user, surat) + ukuran > maks:
        raise ValidasiUnggahan("Total lampiran melebihi batas 1 GB per surat.")

    ident = uuid.uuid4()
    mime = mimetypes.guess_type(nama)[0] or "application/octet-stream"
    unggahan = UnggahanSementara(
        id=ident,
        pengguna=user,
        nama_asli=nama,
        ukuran_diklaim=ukuran,
        ekstensi=ekstensi,
        mime_type=mime,
        file=f"staging/{ident.hex}",
        status=StatusUnggahan.MENGUNGGAH,
        kedaluwarsa_pada=timezone.now() + timedelta(hours=24),
    )
    unggahan.save()
    return unggahan


def simpan_potongan(unggahan: UnggahanSementara, offset: int, data: bytes) -> int:
    with transaction.atomic():
        u = UnggahanSementara.objects.select_for_update().get(pk=unggahan.pk)
        if u.status != StatusUnggahan.MENGUNGGAH:
            raise ValidasiUnggahan("Unggahan tidak aktif.")
        if u.kedaluwarsa_pada <= timezone.now():
            raise ValidasiUnggahan("Unggahan kedaluwarsa.")
        if not data:
            raise ValidasiUnggahan("Potongan kosong.")
        if len(data) > int(settings.UPLOAD_CHUNK_MAX_BYTES):
            raise ValidasiUnggahan("Potongan terlalu besar.")
        if offset != u.ukuran_diterima:
            raise ValidasiUnggahan("Urutan potongan tidak sesuai.")
        if u.ukuran_diterima + len(data) > u.ukuran_diklaim:
            raise ValidasiUnggahan("Melebihi ukuran berkas yang diklaim.")

        path = private_storage.path(u.file.name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "ab") as berkas:
            berkas.write(data)
        u.ukuran_diterima += len(data)
        u.save(update_fields=["ukuran_diterima"])
        unggahan.ukuran_diterima = u.ukuran_diterima
        return u.ukuran_diterima


def _hapus_berkas(obj) -> None:
    try:
        if obj.file and obj.file.name and private_storage.exists(obj.file.name):
            private_storage.delete(obj.file.name)
    except OSError:
        pass


def validasi_isi_berkas(path: str, ekstensi: str) -> str | None:
    """Periksa sidik berkas & tolak arsip berpassword/rusak. Kembalikan alasan atau None."""
    ext = (ekstensi or "").lower()
    try:
        with open(path, "rb") as berkas:
            kepala = berkas.read(16)
    except OSError:
        return "Berkas tidak dapat dibaca."

    if ext == "pdf":
        if not kepala.startswith(b"%PDF-"):
            return "Berkas PDF tidak valid."
    elif ext in ("zip", "docx", "xlsx", "pptx", "odt", "ods", "odp"):
        if not zipfile.is_zipfile(path):
            return "Arsip rusak"
        try:
            with zipfile.ZipFile(path) as zf:
                if any(info.flag_bits & 0x1 for info in zf.infolist()):
                    return "Berpassword"
        except (zipfile.BadZipFile, OSError):
            return "Arsip rusak"
    elif ext == "rar":
        if not kepala.startswith(b"Rar!\x1a\x07"):
            return "Arsip RAR rusak"
        try:
            with rarfile.RarFile(path) as rf:
                if rf.needs_password():
                    return "Berpassword"
                if not rf.infolist():
                    return "Arsip RAR rusak"
        except Exception:
            return "Arsip RAR rusak"
    elif ext in ("jpg", "jpeg", "png", "webp", "gif"):
        try:
            with Image.open(path) as gambar:
                gambar.verify()
        except Exception:
            return "Berkas gambar tidak valid."
    return None


def _sha256_berkas(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as berkas:
        for potongan in iter(lambda: berkas.read(65536), b""):
            h.update(potongan)
    return h.hexdigest()


def selesaikan_unggahan(unggahan: UnggahanSementara) -> UnggahanSementara:
    u = UnggahanSementara.objects.get(pk=unggahan.pk)
    if u.status != StatusUnggahan.MENGUNGGAH:
        raise ValidasiUnggahan("Unggahan tidak aktif.")
    if u.ukuran_diterima != u.ukuran_diklaim:
        raise ValidasiUnggahan("Ukuran berkas belum lengkap.")

    path = private_storage.path(u.file.name)
    if not os.path.exists(path):
        raise ValidasiUnggahan("Berkas unggahan tidak ditemukan.")

    u.sha256 = _sha256_berkas(path)
    alasan = validasi_isi_berkas(path, u.ekstensi)
    if alasan:
        u.status = StatusUnggahan.DITOLAK
        u.alasan_ditolak = alasan[:200]
        u.scan_selesai_at = timezone.now()
        u.save()
        _hapus_berkas(u)
        layanan_scan.catat_tolak(u, alasan)
        return u

    u.status = StatusUnggahan.MENUNGGU
    u.scan_berikutnya_pada = timezone.now()
    u.save()
    if getattr(settings, "SCAN_INLINE", False):
        layanan_scan.scan_objek(u)
    u.refresh_from_db()
    return u


def batalkan_unggahan(unggahan: UnggahanSementara) -> None:
    _hapus_berkas(unggahan)
    unggahan.delete()


def konversi_ke_lampiran(unggahan: UnggahanSementara, surat, user) -> Lampiran:
    if unggahan.status not in (
        StatusUnggahan.MENUNGGU,
        StatusUnggahan.MEMINDAI,
        StatusUnggahan.BERSIH,
    ):
        raise ValidasiUnggahan("Lampiran tidak dapat dilampirkan.")

    ekstensi = unggahan.ekstensi if unggahan.ekstensi in EKSTENSI_DIIZINKAN else "berkas"
    nama_baru = f"lampiran/{uuid.uuid4().hex}.{ekstensi}"
    sumber = private_storage.path(unggahan.file.name)
    tujuan = private_storage.path(nama_baru)
    os.makedirs(os.path.dirname(tujuan), exist_ok=True)
    shutil.move(sumber, tujuan)

    lampiran = Lampiran.objects.create(
        surat=surat,
        nama_asli=unggahan.nama_asli,
        file=nama_baru,
        ukuran=unggahan.ukuran_diklaim,
        ekstensi=unggahan.ekstensi,
        mime_type=unggahan.mime_type,
        sha256=unggahan.sha256,
        status_scan=unggahan.status,
        alasan_ditolak=unggahan.alasan_ditolak,
        scan_selesai_at=unggahan.scan_selesai_at,
        scan_percobaan=unggahan.scan_percobaan,
        scan_berikutnya_pada=unggahan.scan_berikutnya_pada,
        diunggah_oleh=user,
    )
    unggahan.delete()
    return lampiran


def bersihkan_kedaluwarsa() -> int:
    sekarang = timezone.now()
    jumlah = 0
    for u in UnggahanSementara.objects.filter(kedaluwarsa_pada__lt=sekarang):
        _hapus_berkas(u)
        u.delete()
        jumlah += 1
    return jumlah
