import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import Role, User
from apps.arsip.models import ActivityLog, Kategori, Lampiran, StatusScan, Surat

pytestmark = pytest.mark.django_db


@pytest.fixture
def lingkungan_demo(settings, tmp_path):
    settings.DEBUG = True
    settings.SCAN_BACKEND = "dev-noop"
    settings.SCAN_INLINE = False
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    settings.BRANDING_STORAGE_ROOT = tmp_path / "branding"
    return settings


def test_seed_demo_membuat_data_dan_idempoten(lingkungan_demo, capsys):
    call_command("seed_demo")
    jumlah_user = User.objects.count()
    jumlah_kategori = Kategori.objects.count()
    jumlah_surat = Surat.all_objects.count()
    jumlah_lampiran = Lampiran.objects.count()
    jumlah_log = ActivityLog.objects.count()

    assert jumlah_user == 4
    assert jumlah_kategori == 4
    assert jumlah_surat >= 10
    assert Surat.all_objects.filter(deleted_at__isnull=False).count() >= 2
    assert jumlah_lampiran >= 3
    assert Lampiran.objects.filter(status_scan=StatusScan.BERSIH).exists()
    assert Lampiran.objects.filter(status_scan=StatusScan.MENUNGGU).exists()
    assert jumlah_log >= 1
    assert Surat.all_objects.filter(tingkat_akses="sangat_rahasia").exists()
    assert User.objects.get(username="m.wenda").role == Role.ADMIN
    assert User.objects.get(username="m.wenda").check_password("Demo12345!")

    call_command("seed_demo")
    assert User.objects.count() == jumlah_user
    assert Kategori.objects.count() == jumlah_kategori
    assert Surat.all_objects.count() == jumlah_surat
    assert Lampiran.objects.count() == jumlah_lampiran
    assert ActivityLog.objects.count() == jumlah_log


def test_seed_demo_ditolak_bila_debug_false(settings, tmp_path):
    settings.DEBUG = False
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    with pytest.raises(CommandError):
        call_command("seed_demo")
