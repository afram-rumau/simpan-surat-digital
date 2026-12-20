#!/usr/bin/env bash
# Pasang & aktifkan layanan systemd Simpan Surat Digital (jalankan sebagai root / sudo).
# Pemakaian: sudo bash deploy/cloudpanel/setup-systemd.sh <site_user> <domain> [app_port]
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "!! Jalankan sebagai root: sudo bash deploy/cloudpanel/setup-systemd.sh <site_user> <domain> [app_port]"
  exit 1
fi

SITE_USER="${1:-}"
DOMAIN="${2:-}"
APP_PORT="${3:-8000}"

if [ -z "$SITE_USER" ] || [ -z "$DOMAIN" ]; then
  echo "Pemakaian: sudo bash setup-systemd.sh <site_user> <domain> [app_port]"
  echo "Contoh:    sudo bash setup-systemd.sh stkiphermontimika-arsip arsip.stkiphermontimika.ac.id 8000"
  exit 1
fi

APP_DIR="/home/${SITE_USER}/htdocs/${DOMAIN}"
if [ ! -d "$APP_DIR" ]; then
  echo "!! Direktori aplikasi tidak ditemukan: $APP_DIR"
  exit 1
fi
if [ ! -x "$APP_DIR/venv/bin/gunicorn" ]; then
  echo "!! Gunicorn belum terpasang di $APP_DIR/venv. Jalankan dulu: bash deploy/cloudpanel/install.sh"
  exit 1
fi
if [ ! -f "$APP_DIR/.env" ]; then
  echo "!! Berkas $APP_DIR/.env belum ada. Jalankan dulu: bash deploy/cloudpanel/install.sh"
  exit 1
fi
ENV_OWNER="$(stat -c '%U' "$APP_DIR/.env" 2>/dev/null || echo "")"
if [ "$ENV_OWNER" != "$SITE_USER" ]; then
  echo "!! Pemilik $APP_DIR/.env adalah '${ENV_OWNER:-?}', padahal Site User yang diminta '${SITE_USER}'."
  echo "   Layanan tidak akan bisa membaca .env (Permission denied). Perbaiki dulu:"
  echo "   chown -R ${SITE_USER}:${SITE_USER} \"$APP_DIR\" && chmod 600 \"$APP_DIR/.env\""
  exit 1
fi

for unit in simpan-surat.service simpan-surat-worker.service; do
  sed \
    -e "s|__SITE_USER__|${SITE_USER}|g" \
    -e "s|__APP_DIR__|${APP_DIR}|g" \
    -e "s|__APP_PORT__|${APP_PORT}|g" \
    "$APP_DIR/deploy/cloudpanel/${unit}.tpl" > "/etc/systemd/system/${unit}"
  chmod 644 "/etc/systemd/system/${unit}"
  echo "==> Terpasang: /etc/systemd/system/${unit}"
done

systemctl daemon-reload
systemctl enable --now simpan-surat.service simpan-surat-worker.service
systemctl --no-pager --full status simpan-surat.service simpan-surat-worker.service || true

echo
echo "Selesai. Pastikan:"
echo "  - .env berisi APP_PORT=${APP_PORT}"
echo "  - Vhost CloudPanel memuat: client_max_body_size 20m;"
echo "  - Log: journalctl -u simpan-surat -u simpan-surat-worker -f"
