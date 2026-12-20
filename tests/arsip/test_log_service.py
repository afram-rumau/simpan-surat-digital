import pytest
from django.test import RequestFactory

from apps.arsip.models import JenisAktivitas
from apps.arsip.services.log import catat_aktivitas, ip_klien, log_dari_request

pytestmark = pytest.mark.django_db


def test_catat_aktivitas_snapshot_dan_truncate(admin_user):
    log = catat_aktivitas(
        admin_user,
        JenisAktivitas.LOGIN_SUKSES,
        objek_tipe="login",
        objek_id="1",
        objek_label="L" * 300,
        ringkasan="R" * 600,
        ip="10.0.0.5",
    )
    log.refresh_from_db()
    assert log.user == admin_user
    assert log.username_snapshot == "admin"
    assert log.nama_snapshot == "Dr. Markus Wenda"
    assert log.peran_snapshot == "admin"
    assert len(log.objek_label) == 255
    assert len(log.ringkasan) == 500
    assert log.ip_address == "10.0.0.5"


def test_catat_aktivitas_tanpa_user():
    log = catat_aktivitas(None, JenisAktivitas.LOGIN_GAGAL, ringkasan="Gagal")
    assert log.user is None
    assert log.username_snapshot == ""
    assert log.nama_snapshot == ""
    assert log.ringkasan == "Gagal"


def test_ip_klien_forwarded_for():
    rf = RequestFactory()
    req = rf.get("/", HTTP_X_FORWARDED_FOR="203.0.113.9, 10.0.0.1", REMOTE_ADDR="127.0.0.1")
    assert ip_klien(req) == "203.0.113.9"
    req2 = rf.get("/", REMOTE_ADDR="10.1.2.3")
    assert ip_klien(req2) == "10.1.2.3"
    req3 = rf.get("/", HTTP_X_FORWARDED_FOR="bukan-ip", REMOTE_ADDR="10.1.2.4")
    assert ip_klien(req3) == "10.1.2.4"


def test_log_dari_request_isi_user_dan_ip(admin_user):
    rf = RequestFactory()
    req = rf.post("/", REMOTE_ADDR="10.1.2.3")
    req.user = admin_user
    log = log_dari_request(req, JenisAktivitas.TAMBAH_SURAT, objek_label="001/TEST/2026")
    assert log.user == admin_user
    assert log.ip_address == "10.1.2.3"
    assert log.objek_label == "001/TEST/2026"
