"""Settings untuk pytest (database uji MySQL, pemindai dev-noop)."""
from .dev import *  # noqa: F401,F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
SCAN_BACKEND = "dev-noop"
SCAN_INLINE = True

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "simpan-surat-test",
    }
}

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
