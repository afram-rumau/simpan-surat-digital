import pytest
from django.db import OperationalError, connection


@pytest.mark.django_db
def test_healthz_ok(client):
    respons = client.get("/healthz/")
    assert respons.status_code == 200
    data = respons.json()
    assert data["status"] == "ok"
    assert data["db"] == "ok"
    assert "waktu" in data


@pytest.mark.django_db
def test_healthz_db_gagal_503(client, monkeypatch):
    def kursor_rusak():
        raise OperationalError("database tidak dapat dihubungi")

    monkeypatch.setattr(connection, "cursor", kursor_rusak)
    respons = client.get("/healthz/")
    assert respons.status_code == 503
    data = respons.json()
    assert data["status"] == "error"
    assert data["db"] == "error"
