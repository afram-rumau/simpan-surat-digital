"""Layanan pemindaian antivirus (ClamAV) dengan karantina & backoff."""
import logging
import os
import shutil
import socket
import struct
import subprocess
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q
from django.utils import timezone

from apps.arsip.models import (
    JenisAktivitas,
    Lampiran,
    UnggahanSementara,
)
from apps.arsip.services.log import catat_aktivitas
from apps.core.storage import private_storage

logger = logging.getLogger(__name__)

JEDA_MAKS_DETIK = 300
STATUS_MENUNGGU = "menunggu"
STATUS_MEMINDAI = "memindai"
STATUS_BERSIH = "bersih"
STATUS_DITOLAK = "ditolak"


class PemindaiTidakTersedia(Exception):
    """Pemindai tidak dapat dihubungi/ditemukan; berkas tetap karantina & dicoba ulang."""


class GalatPermanenPemindaian(Exception):
    """Berkas tidak dapat diperiksa lengkap; berkas ditolak."""


class Terinfeksi(Exception):
    def __init__(self, signature: str):
        super().__init__(signature)
        self.signature = signature or "tidak diketahui"


def _pindai_clamd(path: str) -> None:
    host = settings.CLAMD_HOST
    port = int(settings.CLAMD_PORT)
    try:
        with socket.create_connection((host, port), timeout=10) as sock:
            sock.settimeout(30)
            sock.sendall(b"zINSTREAM\0")
            with open(path, "rb") as berkas:
                while True:
                    potongan = berkas.read(65536)
                    if not potongan:
                        break
                    sock.sendall(struct.pack("!I", len(potongan)) + potongan)
            sock.sendall(struct.pack("!I", 0))
            data = b""
            while b"\0" not in data:
                potongan = sock.recv(4096)
                if not potongan:
                    break
                data += potongan
    except (OSError, socket.timeout) as exc:
        raise PemindaiTidakTersedia(str(exc)) from exc

    respons = data.split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    if respons.endswith("OK"):
        return
    if "FOUND" in respons:
        signature = respons.split(":", 1)[-1].strip()
        if signature.endswith("FOUND"):
            signature = signature[: -len("FOUND")].strip()
        raise Terinfeksi(signature or "tidak diketahui")
    if "ERROR" in respons:
        raise GalatPermanenPemindaian(respons)
    raise GalatPermanenPemindaian("Respons pemindai tidak dikenal.")


def _pindai_clamscan(path: str) -> None:
    biner = settings.CLAMSCAN_BIN or "clamscan"
    if shutil.which(biner) is None and not os.path.exists(biner):
        raise PemindaiTidakTersedia("clamscan tidak ditemukan.")
    try:
        hasil = subprocess.run(
            [biner, "--no-summary", "--stdout", path],
            capture_output=True,
            text=True,
            timeout=600,
        )
    except FileNotFoundError as exc:
        raise PemindaiTidakTersedia("clamscan tidak ditemukan.") from exc
    except subprocess.TimeoutExpired as exc:
        raise PemindaiTidakTersedia("Waktu pemindaian habis.") from exc

    if hasil.returncode == 0:
        return
    if hasil.returncode == 1:
        signature = "Terdeteksi virus"
        for baris in (hasil.stdout or "").splitlines():
            bersih = baris.strip()
            if bersih.endswith("FOUND"):
                signature = bersih.split(":", 1)[-1].strip()[: -len("FOUND")].strip() or signature
                break
        raise Terinfeksi(signature)
    keluaran = f"{hasil.stdout or ''}\n{hasil.stderr or ''}".lower()
    if "size limit" in keluaran or "limit exceeded" in keluaran:
        raise GalatPermanenPemindaian("Berkas melebihi batas pemindaian pemindai")
    raise GalatPermanenPemindaian("Berkas tidak dapat diperiksa lengkap")


def pindai_berkas(path: str) -> None:
    """Pindai satu berkas; raise salah satu exception di atas bila tidak bersih."""
    backend = (settings.SCAN_BACKEND or "").lower()
    if backend == "dev-noop":
        if not settings.DEBUG:
            raise ImproperlyConfigured(
                "SCAN_BACKEND=dev-noop hanya boleh digunakan saat DEBUG=True."
            )
        return
    if backend == "clamd":
        return _pindai_clamd(path)
    if backend == "clamscan":
        return _pindai_clamscan(path)
    if backend == "none":
        raise PemindaiTidakTersedia("Pemindai tidak dikonfigurasi.")
    raise PemindaiTidakTersedia(f"Backend pemindai tidak dikenal: {backend}")


def catat_tolak(obj, alasan: str) -> None:
    if isinstance(obj, Lampiran):
        user = obj.diunggah_oleh
        label = obj.surat.nomor_surat
        tipe = "lampiran"
        objek_id = str(obj.pk)
    else:
        user = obj.pengguna
        label = obj.nama_asli
        tipe = "unggahan"
        objek_id = str(getattr(obj, "pk", ""))
    catat_aktivitas(
        user,
        JenisAktivitas.TOLAK_BERKAS,
        objek_tipe=tipe,
        objek_id=objek_id,
        objek_label=label,
        ringkasan=f"{obj.nama_asli} ({alasan})",
    )


def _hapus_berkas(obj) -> None:
    try:
        if obj.file and obj.file.name and private_storage.exists(obj.file.name):
            private_storage.delete(obj.file.name)
    except OSError:
        pass


def _tolak_objek(obj, alasan: str) -> None:
    obj.status = STATUS_DITOLAK
    obj.alasan_ditolak = alasan[:200]
    obj.scan_selesai_at = timezone.now()
    obj.scan_percobaan = 0
    obj.save(update_fields=["status", "alasan_ditolak", "scan_selesai_at", "scan_percobaan"])
    _hapus_berkas(obj)
    catat_tolak(obj, alasan)


def _jadwalkan_ulang(obj) -> None:
    obj.status = STATUS_MENUNGGU
    obj.scan_percobaan = (obj.scan_percobaan or 0) + 1
    jeda = min(2 ** obj.scan_percobaan, JEDA_MAKS_DETIK)
    obj.scan_berikutnya_pada = timezone.now() + timedelta(seconds=jeda)
    obj.save(update_fields=["status", "scan_percobaan", "scan_berikutnya_pada"])


def scan_objek(obj) -> None:
    """Pindai Lampiran atau UnggahanSementara dan perbarui statusnya."""
    obj.status = STATUS_MEMINDAI
    obj.save(update_fields=["status"])
    try:
        path = private_storage.path(obj.file.name) if obj.file and obj.file.name else ""
    except Exception:
        path = ""
    if not path or not os.path.exists(path):
        _tolak_objek(obj, "Tidak dapat diperiksa lengkap: Berkas tidak ditemukan")
        return
    try:
        pindai_berkas(path)
    except Terinfeksi as exc:
        _tolak_objek(obj, f"Terdeteksi virus: {exc.signature}")
        return
    except GalatPermanenPemindaian as exc:
        _tolak_objek(obj, f"Tidak dapat diperiksa lengkap: {exc}")
        return
    except PemindaiTidakTersedia:
        _jadwalkan_ulang(obj)
        return
    except Exception:
        logger.exception("Galat tak terduga saat memindai %s", getattr(obj, "pk", obj))
        _jadwalkan_ulang(obj)
        return

    obj.status = STATUS_BERSIH
    obj.scan_selesai_at = timezone.now()
    obj.scan_percobaan = 0
    obj.scan_berikutnya_pada = None
    obj.save(update_fields=["status", "scan_selesai_at", "scan_percobaan", "scan_berikutnya_pada"])


def proses_antrean_scan(batas: int = 10) -> int:
    sekarang = timezone.now()
    diproses = 0
    for model, nama_field_status in (
        (UnggahanSementara, "status"),
        (Lampiran, "status_scan"),
    ):
        if diproses >= batas:
            break
        qs = (
            model.objects.filter(**{nama_field_status: STATUS_MENUNGGU})
            .filter(Q(scan_berikutnya_pada__isnull=True) | Q(scan_berikutnya_pada__lte=sekarang))
            .order_by("scan_berikutnya_pada", "pk")
        )
        for obj in qs[: batas - diproses]:
            try:
                scan_objek(obj)
            except Exception:
                logger.exception("Worker gagal memproses %s %s", model.__name__, obj.pk)
            diproses += 1
    return diproses


def status_pemindai() -> dict:
    backend = (settings.SCAN_BACKEND or "").lower()
    mode = "pengembangan" if settings.DEBUG else "produksi"
    if backend == "dev-noop":
        if settings.DEBUG:
            return {
                "backend": "dev-noop",
                "tersedia": True,
                "mode": mode,
                "pesan": "Mode pengembangan: pemindaian antivirus dilewati (dev-noop).",
            }
        return {
            "backend": "dev-noop",
            "tersedia": False,
            "mode": mode,
            "pesan": "dev-noop tidak diizinkan di produksi.",
        }
    if backend == "clamd":
        try:
            with socket.create_connection((settings.CLAMD_HOST, int(settings.CLAMD_PORT)), timeout=1):
                pass
            return {
                "backend": "clamd",
                "tersedia": True,
                "mode": mode,
                "pesan": f"Terhubung ke clamd {settings.CLAMD_HOST}:{settings.CLAMD_PORT}.",
            }
        except OSError:
            return {
                "backend": "clamd",
                "tersedia": False,
                "mode": mode,
                "pesan": f"clamd tidak dapat dihubungi di {settings.CLAMD_HOST}:{settings.CLAMD_PORT}.",
            }
    if backend == "clamscan":
        biner = settings.CLAMSCAN_BIN or "clamscan"
        ada = bool(shutil.which(biner)) or os.path.exists(biner)
        return {
            "backend": "clamscan",
            "tersedia": ada,
            "mode": mode,
            "pesan": "clamscan tersedia." if ada else "clamscan tidak ditemukan di server.",
        }
    return {
        "backend": backend or "-",
        "tersedia": False,
        "mode": mode,
        "pesan": "Pemindai tidak dikonfigurasi.",
    }
