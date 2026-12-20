import pytest
from django.core.management import call_command

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db


def test_buat_admin_dari_env(monkeypatch, settings):
    monkeypatch.setenv("ADMIN_USERNAME", "superadmin")
    monkeypatch.setenv("ADMIN_EMAIL", "superadmin@stkip-hermon.ac.id")
    monkeypatch.setenv("ADMIN_PASSWORD", "RahasiaSekali123")
    call_command("buat_admin")

    user = User.objects.get(username="superadmin")
    assert user.role == Role.ADMIN
    assert user.is_active is True
    assert user.email == "superadmin@stkip-hermon.ac.id"
    assert user.check_password("RahasiaSekali123")


def test_buat_admin_idempoten(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "superadmin")
    monkeypatch.setenv("ADMIN_EMAIL", "superadmin@stkip-hermon.ac.id")
    monkeypatch.setenv("ADMIN_PASSWORD", "RahasiaSekali123")
    call_command("buat_admin")
    call_command("buat_admin")
    assert User.objects.filter(username="superadmin").count() == 1
    assert User.objects.get(username="superadmin").role == Role.ADMIN
