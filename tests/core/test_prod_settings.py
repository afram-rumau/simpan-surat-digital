import os
import subprocess
import sys
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parents[2]


def env_prod(**override):
    env = os.environ.copy()
    env.update(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings.prod",
            "DJANGO_SECRET_KEY": "s" * 48,
            "DJANGO_DEBUG": "0",
            "DJANGO_ALLOWED_HOSTS": "arsip.example.ac.id",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://arsip.example.ac.id",
            "DB_NAME": "simpan_surat",
            "DB_USER": "simpan_surat",
            "DB_PASSWORD": "rahasia",
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "3306",
            "SCAN_BACKEND": "clamd",
            "SCAN_INLINE": "0",
        }
    )
    env.update(override)
    return env


def test_settings_prod_aman():
    kode = (
        "import json, config.settings.prod as s;"
        "print(json.dumps({'DEBUG': s.DEBUG, 'SESSION_COOKIE_SECURE': s.SESSION_COOKIE_SECURE,"
        "'CSRF_COOKIE_SECURE': s.CSRF_COOKIE_SECURE, 'SECURE_HSTS_SECONDS': s.SECURE_HSTS_SECONDS,"
        "'SCAN_BACKEND': s.SCAN_BACKEND, 'X_FRAME_OPTIONS': s.X_FRAME_OPTIONS,"
        "'PROXY': list(s.SECURE_PROXY_SSL_HEADER)}))"
    )
    hasil = subprocess.run(
        [sys.executable, "-c", kode], cwd=BASE_DIR, env=env_prod(), capture_output=True, text=True
    )
    assert hasil.returncode == 0, hasil.stderr
    import json

    data = json.loads(hasil.stdout.strip().splitlines()[-1])
    assert data["DEBUG"] is False
    assert data["SESSION_COOKIE_SECURE"] is True
    assert data["CSRF_COOKIE_SECURE"] is True
    assert data["SECURE_HSTS_SECONDS"] > 0
    assert data["SCAN_BACKEND"] == "clamd"
    assert data["X_FRAME_OPTIONS"] == "SAMEORIGIN"
    assert data["PROXY"] == ["HTTP_X_FORWARDED_PROTO", "https"]


def test_prod_menolak_scan_dev_noop():
    hasil = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=BASE_DIR,
        env=env_prod(SCAN_BACKEND="dev-noop"),
        capture_output=True,
        text=True,
    )
    assert hasil.returncode != 0
    assert "dev-noop" in hasil.stderr


def test_prod_cookie_secure_bisa_dimatikan_untuk_akses_lan_http():
    kode = (
        "import json, config.settings.prod as s;"
        "print(json.dumps([s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE]))"
    )
    hasil = subprocess.run(
        [sys.executable, "-c", kode],
        cwd=BASE_DIR,
        env=env_prod(DJANGO_SECURE_COOKIES="0"),
        capture_output=True,
        text=True,
    )
    assert hasil.returncode == 0, hasil.stderr
    assert json.loads(hasil.stdout.strip().splitlines()[-1]) == [False, False]


def test_prod_menolak_secret_default():
    hasil = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=BASE_DIR,
        env=env_prod(DJANGO_SECRET_KEY="dev-insecure-secret-key-change-me"),
        capture_output=True,
        text=True,
    )
    assert hasil.returncode != 0
    assert "SECRET_KEY" in hasil.stderr


def test_check_deploy_lulus():
    hasil = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy"],
        cwd=BASE_DIR,
        env=env_prod(),
        capture_output=True,
        text=True,
    )
    assert hasil.returncode == 0, hasil.stdout + hasil.stderr


def test_file_deploy_ada_dan_placeholder_lengkap():
    folder = BASE_DIR / "deploy" / "cloudpanel"
    for nama in [
        "install.sh",
        "setup-systemd.sh",
        "setup-lan.sh",
        "backup.sh",
        "restore.sh",
        "gunicorn.conf.py",
        "simpan-surat.service.tpl",
        "simpan-surat-worker.service.tpl",
        ".env.example",
        "backup.env.example",
    ]:
        assert (folder / nama).exists(), nama

    for nama in ["install.sh", "setup-systemd.sh", "setup-lan.sh", "backup.sh", "restore.sh"]:
        isi = (folder / nama).read_text(encoding="utf-8")
        assert isi.startswith("#!/usr/bin/env bash")
        assert "set -euo pipefail" in isi

    lan = (folder / "setup-lan.sh").read_text(encoding="utf-8")
    for kunci in ["DJANGO_SECURE_COOKIES=0", "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS", "ip-lan.conf", "server_name"]:
        assert kunci in lan, kunci

    for nama in ["simpan-surat.service.tpl", "simpan-surat-worker.service.tpl"]:
        isi = (folder / nama).read_text(encoding="utf-8")
        assert "__SITE_USER__" in isi and "__APP_DIR__" in isi
        assert "[Unit]" in isi and "[Service]" in isi and "[Install]" in isi
        assert "Environment=DJANGO_SETTINGS_MODULE=config.settings.prod" in isi

    install = (folder / "install.sh").read_text(encoding="utf-8")
    assert "config.settings.prod" in install, "install.sh harus memakai settings produksi"

    gunicorn = (folder / "gunicorn.conf.py").read_text(encoding="utf-8")
    for kunci in ["bind", "workers", "timeout", "forwarded_allow_ips", "accesslog"]:
        assert kunci in gunicorn

    env_contoh = (folder / ".env.example").read_text(encoding="utf-8")
    for kunci in [
        "DJANGO_SETTINGS_MODULE=config.settings.prod",
        "DJANGO_SECRET_KEY=",
        "DJANGO_ALLOWED_HOSTS=",
        "DB_NAME=",
        "DB_USER=",
        "PRIVATE_STORAGE_ROOT=",
        "BRANDING_STORAGE_ROOT=",
        "SCAN_BACKEND=clamd",
        "SCAN_INLINE=0",
        "GOOGLE_CLIENT_ID=",
        "GOOGLE_CLIENT_SECRET=",
        "APP_PORT=",
    ]:
        assert kunci in env_contoh

    backup_env = (folder / "backup.env.example").read_text(encoding="utf-8")
    assert "BACKUP_DIR=" in backup_env and "BACKUP_KEEP=" in backup_env


def test_vendor_js_tanpa_sourcemap():
    """collectstatic produksi (WhiteNoise manifest) gagal bila JS merujuk .map yang tidak ada."""
    for berkas in (BASE_DIR / "static" / "vendor").glob("*.js"):
        isi = berkas.read_text(encoding="utf-8", errors="ignore")
        assert "sourceMappingURL=" not in isi, berkas.name


def test_dokumentasi_ada():
    for nama in ["README.md", "docs/DEPLOYMENT-CLOUDPANEL.md", "docs/OPERATIONS.md", "docs/PANDUAN-INSTALASI-PEMULA.md"]:
        assert (BASE_DIR / nama).exists(), nama
    deploy = (BASE_DIR / "docs" / "DEPLOYMENT-CLOUDPANEL.md").read_text(encoding="utf-8").lower()
    for kata in ["cloudpanel", "clamav", "google", "client_max_body_size", "systemd", "backup"]:
        assert kata in deploy
    operasional = (BASE_DIR / "docs" / "OPERATIONS.md").read_text(encoding="utf-8").lower()
    assert "backup" in operasional and "restore" in operasional
