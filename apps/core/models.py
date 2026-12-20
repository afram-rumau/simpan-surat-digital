"""Pengaturan aplikasi (singleton) termasuk branding & toggle login Google."""
from django.conf import settings
from django.core.cache import cache
from django.core.validators import RegexValidator
from django.db import models

from .storage import branding_storage

KUNCI_CACHE = "pengaturan"

validasi_warna = RegexValidator(
    r"^#[0-9A-Fa-f]{6}$",
    "Warna harus berformat hex 6 digit, contoh #0E2841.",
)


class Pengaturan(models.Model):
    nama_aplikasi = models.CharField(
        max_length=150,
        default="Simpan Surat Digital — STKIP Hermon Timika",
    )
    logo_vertikal = models.ImageField(upload_to="", storage=branding_storage, blank=True)
    logo_horizontal = models.ImageField(upload_to="", storage=branding_storage, blank=True)
    warna_primary = models.CharField(
        max_length=7, default="#0E2841", validators=[validasi_warna], verbose_name="Warna Primary"
    )
    warna_accent = models.CharField(
        max_length=7, default="#FFD100", validators=[validasi_warna], verbose_name="Warna Accent"
    )
    warna_surface = models.CharField(
        max_length=7, default="#FFFFFF", validators=[validasi_warna], verbose_name="Warna Surface"
    )
    google_login_aktif = models.BooleanField(default=False, verbose_name="Masuk dengan Google aktif")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        verbose_name = "Pengaturan"
        verbose_name_plural = "Pengaturan"

    def __str__(self):
        return self.nama_aplikasi

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(KUNCI_CACHE)

    @classmethod
    def load(cls) -> "Pengaturan":
        return cache.get_or_set(
            KUNCI_CACHE,
            lambda: cls.objects.get_or_create(pk=1)[0],
            300,
        )

    @staticmethod
    def _hex_ke_rgb(warna: str) -> str:
        warna = (warna or "").lstrip("#")
        if len(warna) != 6:
            return "14 40 65"
        try:
            return f"{int(warna[0:2], 16)} {int(warna[2:4], 16)} {int(warna[4:6], 16)}"
        except ValueError:
            return "14 40 65"

    @property
    def primary_rgb(self) -> str:
        return self._hex_ke_rgb(self.warna_primary)

    @property
    def accent_rgb(self) -> str:
        return self._hex_ke_rgb(self.warna_accent)

    @property
    def surface_rgb(self) -> str:
        return self._hex_ke_rgb(self.warna_surface)

    @property
    def google_siap(self) -> bool:
        return bool(
            self.google_login_aktif
            and settings.GOOGLE_CLIENT_ID
            and settings.GOOGLE_CLIENT_SECRET
        )

    def _url_logo(self, jenis: str, berkas) -> str | None:
        if not berkas or not getattr(berkas, "name", ""):
            return None
        try:
            if not berkas.storage.exists(berkas.name):
                return None
            from django.urls import reverse

            versi = int(self.updated_at.timestamp()) if self.updated_at else 0
            return f"{reverse('branding_logo', args=[jenis])}?v={versi}"
        except Exception:
            return None

    @property
    def logo_vertikal_url(self) -> str | None:
        return self._url_logo("vertikal", self.logo_vertikal)

    @property
    def logo_horizontal_url(self) -> str | None:
        return self._url_logo("horizontal", self.logo_horizontal)
