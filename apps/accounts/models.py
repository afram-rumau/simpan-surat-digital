"""Model pengguna kustom Simpan Surat Digital."""
import re

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrator"
    PETUGAS = "petugas", "Petugas"
    PIMPINAN = "pimpinan", "Pimpinan"
    PENGGUNA = "pengguna", "Pengguna biasa"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, username, email, password, **extra_fields):
        if not username:
            raise ValueError("Username wajib diisi.")
        if not email:
            raise ValueError("Email wajib diisi.")
        email = self.normalize_email(email)
        extra_fields.setdefault("role", Role.PENGGUNA)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(username, email, password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", Role.ADMIN)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser harus is_staff=True.")
        return self._create_user(username, email, password, **extra_fields)


class User(AbstractUser):
    nama_lengkap = models.CharField(max_length=150, blank=True)
    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PENGGUNA,
        db_index=True,
        verbose_name="Peran",
    )
    google_sub = models.CharField(max_length=255, blank=True, null=True, unique=True)

    objects = UserManager()

    class Meta:
        verbose_name = "Pengguna"
        verbose_name_plural = "Pengguna"
        ordering = ["nama_lengkap", "username"]

    def __str__(self):
        return self.nama_tampil

    @property
    def nama_tampil(self) -> str:
        return (self.nama_lengkap or "").strip() or self.username

    @property
    def inisial(self) -> str:
        sumber = (self.nama_lengkap or "").strip() or self.username or ""
        kata = [k for k in re.split(r"\s+", sumber) if any(c.isalpha() for c in k)]
        if len(kata) >= 2:
            return (kata[0][0] + kata[1][0]).upper()
        if kata:
            return kata[0][:2].upper()
        return "??"

    @property
    def peran_label(self) -> str:
        return self.get_role_display()

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_petugas(self) -> bool:
        return self.role == Role.PETUGAS

    @property
    def is_pimpinan(self) -> bool:
        return self.role == Role.PIMPINAN

    @property
    def is_pengguna(self) -> bool:
        return self.role == Role.PENGGUNA
