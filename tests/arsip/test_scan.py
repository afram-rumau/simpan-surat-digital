import socket
import struct
import threading
import time
from datetime import timedelta
from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.arsip.models import (
    ActivityLog,
    JenisAktivitas,
    StatusScan,
    StatusUnggahan,
    UnggahanSementara,
)
from apps.arsip.services import scan as layanan_scan
from apps.arsip.services import unggahan as layanan_unggahan

pytestmark = pytest.mark.django_db


class ServerClamdPalsu:
    """Server TCP mini yang meniru protokol INSTREAM clamd."""

    def __init__(self, respons: bytes):
        self.respons = respons
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._layani, daemon=True)
        self.thread.start()

    def _layani(self):
        try:
            conn, _ = self.sock.accept()
        except OSError:
            return
        with conn:
            data = b""
            while b"\0" not in data:
                potong = conn.recv(4096)
                if not potong:
                    break
                data += potong
            # baca potongan sampai panjang 0
            try:
                while True:
                    kepala = conn.recv(4)
                    if len(kepala) < 4:
                        break
                    (panjang,) = struct.unpack("!I", kepala)
                    if panjang == 0:
                        break
                    sisa = panjang
                    while sisa > 0:
                        potong = conn.recv(min(65536, sisa))
                        if not potong:
                            break
                        sisa -= len(potong)
            except OSError:
                pass
            try:
                conn.sendall(self.respons)
            except OSError:
                pass

    def tutup(self):
        try:
            self.sock.close()
        except OSError:
            pass


@pytest.fixture
def berkas_uji(tmp_path):
    path = tmp_path / "contoh.pdf"
    path.write_bytes(b"%PDF-1.4 isi uji clamd")
    return str(path)


@pytest.fixture
def unggahan_menunggu(admin_user, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    isi = b"%PDF-1.4 isi uji scan"
    u = layanan_unggahan.mulai_unggahan(admin_user, "uji.pdf", len(isi))
    layanan_unggahan.simpan_potongan(u, 0, isi)
    with override_settings(SCAN_INLINE=False):
        u = layanan_unggahan.selesaikan_unggahan(u)
    u.refresh_from_db()
    assert u.status == StatusUnggahan.MENUNGGU
    return u


def test_clamd_bersih(berkas_uji, settings):
    server = ServerClamdPalsu(b"stream: OK\0")
    settings.CLAMD_HOST = "127.0.0.1"
    settings.CLAMD_PORT = server.port
    settings.SCAN_BACKEND = "clamd"
    try:
        assert layanan_scan.pindai_berkas(berkas_uji) is None
    finally:
        server.tutup()


def test_clamd_terinfeksi_ditolak_berkas_dihapus_dan_log(unggahan_menunggu, settings):
    server = ServerClamdPalsu(b"stream: Eicar-Test-Signature FOUND\0")
    settings.CLAMD_HOST = "127.0.0.1"
    settings.CLAMD_PORT = server.port
    settings.SCAN_BACKEND = "clamd"
    try:
        layanan_scan.scan_objek(unggahan_menunggu)
    finally:
        server.tutup()
    unggahan_menunggu.refresh_from_db()
    assert unggahan_menunggu.status == StatusUnggahan.DITOLAK
    assert "Terdeteksi virus: Eicar-Test-Signature" in unggahan_menunggu.alasan_ditolak
    assert not layanan_unggahan.private_storage.exists(unggahan_menunggu.file.name)
    log = ActivityLog.objects.filter(jenis=JenisAktivitas.TOLAK_BERKAS).latest("waktu")
    assert log.objek_label == "uji.pdf"


def test_clamd_mati_tetap_menunggu_dan_backoff(unggahan_menunggu, settings):
    # cari port kosong yang pasti tertutup
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port_tertutup = sock.getsockname()[1]
    sock.close()

    settings.CLAMD_HOST = "127.0.0.1"
    settings.CLAMD_PORT = port_tertutup
    settings.SCAN_BACKEND = "clamd"
    sebelum = timezone.now()
    layanan_scan.scan_objek(unggahan_menunggu)
    unggahan_menunggu.refresh_from_db()
    assert unggahan_menunggu.status == StatusUnggahan.MENUNGGU
    assert unggahan_menunggu.scan_percobaan == 1
    assert unggahan_menunggu.scan_berikutnya_pada > sebelum + timedelta(seconds=1)
    assert layanan_unggahan.private_storage.exists(unggahan_menunggu.file.name)


def test_clamd_error_permanen_ditolak(unggahan_menunggu, settings):
    server = ServerClamdPalsu(b"stream: INSTREAM size limit exceeded. ERROR\0")
    settings.CLAMD_HOST = "127.0.0.1"
    settings.CLAMD_PORT = server.port
    settings.SCAN_BACKEND = "clamd"
    try:
        layanan_scan.scan_objek(unggahan_menunggu)
    finally:
        server.tutup()
    unggahan_menunggu.refresh_from_db()
    assert unggahan_menunggu.status == StatusUnggahan.DITOLAK
    assert "Tidak dapat diperiksa lengkap" in unggahan_menunggu.alasan_ditolak
    assert not layanan_unggahan.private_storage.exists(unggahan_menunggu.file.name)


def test_dev_noop_ditolak_bila_debug_false(berkas_uji, settings):
    settings.DEBUG = False
    settings.SCAN_BACKEND = "dev-noop"
    with pytest.raises(ImproperlyConfigured):
        layanan_scan.pindai_berkas(berkas_uji)


def test_backend_tidak_dikenal_dianggap_tidak_tersedia(berkas_uji, settings):
    settings.SCAN_BACKEND = "entah"
    with pytest.raises(layanan_scan.PemindaiTidakTersedia):
        layanan_scan.pindai_berkas(berkas_uji)


def test_proses_antrean_menghormati_backoff(unggahan_menunggu, settings):
    settings.SCAN_BACKEND = "dev-noop"
    settings.DEBUG = True
    UnggahanSementara.objects.filter(pk=unggahan_menunggu.pk).update(
        scan_berikutnya_pada=timezone.now() + timedelta(minutes=5)
    )
    assert layanan_scan.proses_antrean_scan() == 0
    UnggahanSementara.objects.filter(pk=unggahan_menunggu.pk).update(
        scan_berikutnya_pada=timezone.now() - timedelta(seconds=1)
    )
    assert layanan_scan.proses_antrean_scan() == 1
    unggahan_menunggu.refresh_from_db()
    assert unggahan_menunggu.status == StatusUnggahan.BERSIH


def test_worker_lanjut_setelah_galat(unggahan_menunggu, admin_user, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    isi = b"%PDF-1.4 kedua"
    u2 = layanan_unggahan.mulai_unggahan(admin_user, "kedua.pdf", len(isi))
    layanan_unggahan.simpan_potongan(u2, 0, isi)
    with override_settings(SCAN_INLINE=False):
        u2 = layanan_unggahan.selesaikan_unggahan(u2)

    panggilan = {"n": 0}

    def pindai_palsu(path):
        panggilan["n"] += 1
        if panggilan["n"] == 1:
            raise RuntimeError("galat tak terduga")
        return None

    with mock.patch.object(layanan_scan, "pindai_berkas", side_effect=pindai_palsu):
        jumlah = layanan_scan.proses_antrean_scan(batas=10)
    assert jumlah == 2
    unggahan_menunggu.refresh_from_db()
    u2.refresh_from_db()
    status = {unggahan_menunggu.status, u2.status}
    assert status == {StatusUnggahan.MENUNGGU, StatusUnggahan.BERSIH}


def test_status_pemindai_clamd_mati(settings):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port_tertutup = sock.getsockname()[1]
    sock.close()
    settings.SCAN_BACKEND = "clamd"
    settings.CLAMD_HOST = "127.0.0.1"
    settings.CLAMD_PORT = port_tertutup
    info = layanan_scan.status_pemindai()
    assert info["backend"] == "clamd"
    assert info["tersedia"] is False
    assert info["mode"] in ("produksi", "pengembangan")


def test_bersihkan_unggahan_command(admin_user, tmp_path, settings, capsys):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    u = layanan_unggahan.mulai_unggahan(admin_user, "lama.pdf", 4)
    UnggahanSementara.objects.filter(pk=u.pk).update(
        kedaluwarsa_pada=timezone.now() - timedelta(hours=1)
    )
    call_command("bersihkan_unggahan")
    assert not UnggahanSementara.objects.filter(pk=u.pk).exists()


def test_scan_worker_sekali(unggahan_menunggu, settings, capsys):
    settings.SCAN_BACKEND = "dev-noop"
    settings.DEBUG = True
    call_command("scan_worker", "--sekali")
    unggahan_menunggu.refresh_from_db()
    assert unggahan_menunggu.status == StatusUnggahan.BERSIH
