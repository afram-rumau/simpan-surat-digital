"""Konfigurasi Gunicorn Simpan Surat Digital (produksi CloudPanel)."""
import os

bind = f"127.0.0.1:{os.environ.get('APP_PORT', '8000')}"
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
threads = int(os.environ.get("GUNICORN_THREADS", "2"))
timeout = 120
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
forwarded_allow_ips = "127.0.0.1"
proxy_allow_ips = "127.0.0.1"
accesslog = "-"
errorlog = "-"
capture_output = True
