"""Settings produksi (CloudPanel: Gunicorn di belakang Nginx)."""
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

if not SECRET_KEY or SECRET_KEY.startswith("dev-insecure-") or len(SECRET_KEY) < 32:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY produksi wajib diisi dan minimal 32 karakter.")

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS wajib diisi di produksi.")

if SCAN_BACKEND == "dev-noop":
    raise ImproperlyConfigured(
        "SCAN_BACKEND=dev-noop hanya untuk pengembangan. Gunakan clamd atau clamscan di produksi."
    )

# CloudPanel Nginx menangani redirect HTTP->HTTPS dan terminasi TLS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = False
# Akses HTTPS penuh secara default. Set DJANGO_SECURE_COOKIES=0 HANYA bila aplikasi
# juga perlu diakses lewat HTTP polos di jaringan lokal (mis. http://192.168.1.100).
_secure_cookies = env_bool("DJANGO_SECURE_COOKIES", True)
SESSION_COOKIE_SECURE = _secure_cookies
CSRF_COOKIE_SECURE = _secure_cookies
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache_tabel",
    }
}

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
WHITENOISE_MAX_AGE = 31536000 if DEBUG is False else 0
