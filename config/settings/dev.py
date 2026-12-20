"""Settings pengembangan lokal."""
from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
SCAN_BACKEND = "dev-noop"
SCAN_INLINE = True
