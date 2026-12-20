import json
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.arsip.models import StatusUnggahan, UnggahanSementara

pytestmark = pytest.mark.django_db


def _mulai(client, nama="surat.pdf", ukuran=20):
    return client.post(
        "/unggahan/mulai/",
        data=json.dumps({"nama": nama, "ukuran": ukuran}),
        content_type="application/json",
    )


def test_flow_lengkap_mulai_potongan_selesai_status(client, admin_user, scan_dev):
    client.force_login(admin_user)
    r = _mulai(client, nama="surat.pdf", ukuran=14)
    assert r.status_code == 201
    data = r.json()
    uid = data["id"]
    assert data["status"] == "mengunggah"
    assert data["chunk_max"] >= 1024

    r1 = client.post(f"/unggahan/{uid}/potongan/?offset=0", data=b"%PDF-1.4 ", content_type="application/octet-stream")
    assert r1.status_code == 200
    assert r1.json()["diterima"] == 9
    r2 = client.post(f"/unggahan/{uid}/potongan/?offset=9", data=b"halo!", content_type="application/octet-stream")
    assert r2.status_code == 200
    assert r2.json()["diterima"] == 14

    r_selesai = client.post(f"/unggahan/{uid}/selesai/")
    assert r_selesai.status_code == 200
    hasil = r_selesai.json()
    assert hasil["status"] == "bersih"  # scan_dev: inline dev-noop
    assert hasil["nama"] == "surat.pdf"
    assert hasil["ukuran"] == 14
    assert hasil["alasan"] == ""

    r_status = client.get(f"/unggahan/{uid}/status/")
    assert r_status.status_code == 200
    assert r_status.json()["status"] == "bersih"
    assert r_status.json()["id"] == uid


def test_mulai_tidak_valid_dan_ekstensi_ditolak(client, admin_user, scan_dev):
    client.force_login(admin_user)
    r = client.post("/unggahan/mulai/", data="bukan json", content_type="application/json")
    assert r.status_code == 400
    assert "error" in r.json()
    r2 = _mulai(client, nama="virus.exe", ukuran=10)
    assert r2.status_code == 400
    assert "tidak diizinkan" in r2.json()["error"]


def test_potongan_pengguna_lain_404(client, admin_user, petugas_user, scan_dev):
    client.force_login(admin_user)
    uid = _mulai(client, ukuran=5).json()["id"]
    client.force_login(petugas_user)
    r = client.post(f"/unggahan/{uid}/potongan/?offset=0", data=b"12345", content_type="application/octet-stream")
    assert r.status_code == 404
    assert client.get(f"/unggahan/{uid}/status/").status_code == 404
    assert client.post(f"/unggahan/{uid}/selesai/").status_code == 404


def test_unggahan_kedaluwarsa_ditolak(client, admin_user, scan_dev):
    client.force_login(admin_user)
    uid = _mulai(client, ukuran=5).json()["id"]
    UnggahanSementara.objects.filter(pk=uid).update(
        kedaluwarsa_pada=timezone.now() - timedelta(minutes=1)
    )
    r = client.post(f"/unggahan/{uid}/potongan/?offset=0", data=b"12345", content_type="application/octet-stream")
    assert r.status_code == 400
    assert "kedaluwarsa" in r.json()["error"].lower()


def test_offset_tidak_valid_dan_get_potongan_405(client, admin_user, scan_dev):
    client.force_login(admin_user)
    uid = _mulai(client, ukuran=5).json()["id"]
    assert client.post(f"/unggahan/{uid}/potongan/?offset=abc", data=b"1", content_type="application/octet-stream").status_code == 400

    # GET pada endpoint POST → 405
    assert client.get("/unggahan/mulai/").status_code == 405
    assert client.get(f"/unggahan/{uid}/potongan/").status_code == 405
    assert client.get(f"/unggahan/{uid}/selesai/").status_code == 405
    assert client.get(f"/unggahan/{uid}/batal/").status_code == 405


def test_tanpa_login_redirect(client, scan_dev):
    r = _mulai(client, ukuran=5)
    assert r.status_code == 302
    assert r.url.startswith("/masuk/?next=")


def test_batal_menghapus_unggahan(client, admin_user, scan_dev):
    client.force_login(admin_user)
    uid = _mulai(client, ukuran=5).json()["id"]
    client.post(f"/unggahan/{uid}/potongan/?offset=0", data=b"12345", content_type="application/octet-stream")
    r = client.post(f"/unggahan/{uid}/batal/")
    assert r.status_code == 204
    assert not UnggahanSementara.objects.filter(pk=uid).exists()
    assert client.get(f"/unggahan/{uid}/status/").status_code == 404


def test_status_json_pemilik_saja(client, admin_user, petugas_user, scan_dev):
    client.force_login(admin_user)
    uid = _mulai(client, ukuran=5).json()["id"]
    assert client.get(f"/unggahan/{uid}/status/").json()["id"] == uid
    client.force_login(petugas_user)
    assert client.get(f"/unggahan/{uid}/status/").status_code == 404


def test_status_pending_tidak_terpengaruh_scan_inline(client, admin_user, scan_dev, settings):
    settings.SCAN_INLINE = False
    client.force_login(admin_user)
    uid = _mulai(client, ukuran=8).json()["id"]
    client.post(f"/unggahan/{uid}/potongan/?offset=0", data=b"%PDF-1.4", content_type="application/octet-stream")
    r = client.post(f"/unggahan/{uid}/selesai/")
    assert r.status_code == 200
    assert r.json()["status"] == "menunggu"
    assert UnggahanSementara.objects.get(pk=uid).status == StatusUnggahan.MENUNGGU
