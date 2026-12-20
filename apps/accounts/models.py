"""Model pengguna kustom (dilengkapi pada Task 2)."""
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Pengguna aplikasi; field peran & nama lengkap ditambahkan pada Task 2."""

    class Meta:
        verbose_name = "Pengguna"
        verbose_name_plural = "Pengguna"
