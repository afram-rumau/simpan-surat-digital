#!/usr/bin/env bash
# Instalasi Simpan Surat Digital di CloudPanel (Python Site).
# Jalankan sebagai site user dari direktori proyek:  bash deploy/cloudpanel/install.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$APP_DIR"
echo "==> Direktori aplikasi: $APP_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "!! python3 tidak ditemukan. Pastikan Python 3.12+ terpasang (CloudPanel Python Site)."
  exit 1
fi

echo "==> [1/6] Virtualenv & dependensi"
if [ ! -d venv ]; then
  "$PYTHON_BIN" -m venv venv
fi
./venv/bin/pip install --upgrade pip wheel >/dev/null
./venv/bin/pip install -r requirements.txt

echo "==> [2/6] Konfigurasi .env"
if [ ! -f .env ]; then
  cp deploy/cloudpanel/.env.example .env
  chmod 600 .env
  echo "!! Berkas .env baru dibuat dari template."
  echo "   Edit .env (DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, DB_*, PRIVATE_STORAGE_ROOT, dll) lalu jalankan ulang:"
  echo "   bash deploy/cloudpanel/install.sh"
  exit 1
fi
set -a
# shellcheck disable=SC1091
. ./.env
set +a

# Semua perintah manage.py (migrate, collectstatic, check, createcachetable, buat_admin)
# WAJIB memakai settings produksi agar manifest staticfiles (WhiteNoise) ikut terbentuk
# dan validasi produksi (SECRET_KEY, ALLOWED_HOSTS, SCAN_BACKEND) benar-benar dijalankan.
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}"
echo "==> [2/6] Konfigurasi .env (settings: $DJANGO_SETTINGS_MODULE)"

mkdir -p "${PRIVATE_STORAGE_ROOT:-$APP_DIR/storage/private}" "${BRANDING_STORAGE_ROOT:-$APP_DIR/storage/branding}" storage/private storage/branding

echo "==> [3/6] Migrasi database"
./venv/bin/python manage.py migrate --noinput

echo "==> [4/6] Kumpulkan berkas statis"
./venv/bin/python manage.py collectstatic --noinput

echo "==> [5/6] Tabel cache & pemeriksaan"
./venv/bin/python manage.py createcachetable
./venv/bin/python manage.py check

echo "==> [6/6] Akun Administrator"
if [ -n "${ADMIN_USERNAME:-}" ] && [ -n "${ADMIN_EMAIL:-}" ] && [ -n "${ADMIN_PASSWORD:-}" ]; then
  ./venv/bin/python manage.py buat_admin
else
  echo "   ADMIN_* tidak diisi di .env. Buat manual dengan:"
  echo "   DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py buat_admin --username admin --email admin@domain --password 'SandiKuat123'"
fi

cat <<'CATATAN'

Instalasi selesai. Langkah berikutnya (lihat docs/DEPLOYMENT-CLOUDPANEL.md):
  1. systemd (root): sudo bash deploy/cloudpanel/setup-systemd.sh <site_user> <domain> <app_port>
  2. Vhost CloudPanel: tambahkan  client_max_body_size 20m;  di server block.
  3. SSL Let's Encrypt di CloudPanel (SSL/TLS).
  4. ClamAV: pasang clamav-daemon, aktifkan TCPSocket 3310 / TCPAddr 127.0.0.1.
  5. Backup mingguan: atur deploy/cloudpanel/backup.env lalu cron 0 2 * * 0.
6. Akses LAN (root): sudo bash deploy/cloudpanel/setup-lan.sh <site_user> <domain> <ip_lan> <app_port>
CATATAN
