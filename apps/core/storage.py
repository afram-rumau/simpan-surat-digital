"""Penyimpanan berkas privat & branding (di luar web root, lokasi dinamis dari settings)."""
import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class _StorageLokasiDinamis(FileSystemStorage):
    """FileSystemStorage yang membaca folder dari setting setiap saat (mudah diuji/di-override)."""

    setting_lokasi = "MEDIA_ROOT"

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", None)
        kwargs.setdefault("base_url", None)
        super().__init__(*args, **kwargs)

    @property
    def base_location(self):
        return str(getattr(settings, self.setting_lokasi))

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    @property
    def base_url(self):
        return None


class PrivateStorage(_StorageLokasiDinamis):
    setting_lokasi = "PRIVATE_STORAGE_ROOT"


class BrandingStorage(_StorageLokasiDinamis):
    setting_lokasi = "BRANDING_STORAGE_ROOT"


private_storage = PrivateStorage()
branding_storage = BrandingStorage()
