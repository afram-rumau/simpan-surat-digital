#!/usr/bin/env bash
# Aktifkan akses aplikasi dari jaringan lokal (LAN) lewat http://<IP_LAN>/ (Nginx port 80).
# Pemakaian: sudo bash deploy/cloudpanel/setup-lan.sh <site_user> <domain> [lan_ip] [app_port]
# Contoh:    sudo bash deploy/cloudpanel/setup-lan.sh simpan-surat arsip.stkiphermon.web.id 192.168.1.100 8000
# Aman dijalankan berulang (idempoten).
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "!! Jalankan sebagai root: sudo bash deploy/cloudpanel/setup-lan.sh <site_user> <domain> [lan_ip] [app_port]"
  exit 1
fi

SITE_USER="${1:-}"
DOMAIN="${2:-}"
LAN_IP="${3:-}"
APP_PORT="${4:-8000}"

if [ -z "$SITE_USER" ] || [ -z "$DOMAIN" ]; then
  echo "Pemakaian: sudo bash setup-lan.sh <site_user> <domain> [lan_ip] [app_port]"
  echo "Contoh:    sudo bash setup-lan.sh simpan-surat arsip.stkiphermon.web.id 192.168.1.100 8000"
  exit 1
fi

if [ -z "$LAN_IP" ]; then
  LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
fi
if [ -z "$LAN_IP" ]; then
  echo "!! IP LAN tidak terdeteksi. Isi argumen ke-3, contoh: 192.168.1.100"
  exit 1
fi
if ! printf '%s' "$LAN_IP" | grep -Eq '^[0-9]{1,3}(\.[0-9]{1,3}){3}$'; then
  echo "!! IP LAN tidak valid: $LAN_IP"
  exit 1
fi
if ! printf '%s' "$APP_PORT" | grep -Eq '^[0-9]+$'; then
  echo "!! Port aplikasi tidak valid: $APP_PORT"
  exit 1
fi

APP_DIR="/home/${SITE_USER}/htdocs/${DOMAIN}"
if [ ! -d "$APP_DIR" ]; then
  echo "!! Direktori aplikasi tidak ditemukan: $APP_DIR"
  echo "   Pastikan Site User & domain benar (cek: ls /home)."
  exit 1
fi
ENV_FILE="$APP_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
  echo "!! Berkas $ENV_FILE belum ada. Jalankan dulu sebagai site user: bash deploy/cloudpanel/install.sh"
  exit 1
fi

echo "==> [1/6] Memperbarui .env untuk akses LAN ($LAN_IP)"

tambah_nilai() {
  local key="$1" val="$2" file="$3" current baru
  current="$(grep -E "^${key}=" "$file" | tail -n1 | cut -d= -f2- || true)"
  if [ -z "$current" ]; then
    printf '%s=%s\n' "$key" "$val" >> "$file"
  elif ! printf '%s' "$current" | tr ',' '\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' | grep -Fxq "$val"; then
    baru="${current},${val}"
    sed -i "s|^${key}=.*|${key}=${baru}|" "$file"
  fi
}

if grep -q '^DJANGO_SECURE_COOKIES=' "$ENV_FILE"; then
  sed -i 's/^DJANGO_SECURE_COOKIES=.*/DJANGO_SECURE_COOKIES=0/' "$ENV_FILE"
else
  printf '\nDJANGO_SECURE_COOKIES=0\n' >> "$ENV_FILE"
fi
tambah_nilai DJANGO_ALLOWED_HOSTS "$LAN_IP" "$ENV_FILE"
tambah_nilai DJANGO_CSRF_TRUSTED_ORIGINS "http://${LAN_IP}" "$ENV_FILE"
chown "${SITE_USER}:${SITE_USER}" "$ENV_FILE"
chmod 600 "$ENV_FILE"
echo "   .env: ALLOWED_HOSTS & CSRF_TRUSTED_ORIGINS memuat ${LAN_IP}; DJANGO_SECURE_COOKIES=0"

echo "==> [2/6] Menulis vhost Nginx untuk IP LAN: /etc/nginx/sites-enabled/ip-lan.conf"
NGINX_CONF="/etc/nginx/sites-enabled/ip-lan.conf"
cat > "$NGINX_CONF" <<EOF
# Dibuat oleh deploy/cloudpanel/setup-lan.sh — akses LAN Simpan Surat Digital
server {
    listen 80;
    server_name ${LAN_IP};
    client_max_body_size 20m;

    location / {
        proxy_pass http://127.0.0.1:${APP_PORT};
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
        proxy_read_timeout 120s;
    }
}
EOF
chmod 644 "$NGINX_CONF"
if ! nginx -t; then
  echo "!! Konfigurasi Nginx tidak valid. Periksa $NGINX_CONF"
  exit 1
fi
systemctl reload nginx
if ! nginx -T 2>/dev/null | grep -q "server_name ${LAN_IP};"; then
  echo "   (Peringatan: blok ${LAN_IP} tidak terlihat di 'nginx -T'; cek include sites-enabled di nginx.conf)"
fi

echo "==> [3/6] Firewall"
if command -v ufw >/dev/null 2>&1; then
  if ufw status 2>/dev/null | grep -qi 'Status: active'; then
    ufw allow 80/tcp >/dev/null || true
    echo "   ufw aktif: port 80/tcp diizinkan."
  else
    echo "   ufw tidak aktif (tidak ada perubahan)."
  fi
else
  echo "   ufw tidak terpasang — pastikan firewall/security group mengizinkan port 80 TCP."
fi

echo "==> [4/6] Restart layanan aplikasi"
if [ ! -f /etc/systemd/system/simpan-surat.service ] || ! systemctl restart simpan-surat simpan-surat-worker; then
  echo "!! Gagal restart layanan. Pastikan setup-systemd.sh sudah dijalankan & .env benar."
  journalctl -u simpan-surat -n 30 --no-pager || true
  exit 1
fi

echo "==> [5/6] Menunggu aplikasi siap"
siap=0
for _ in $(seq 1 15); do
  if curl -s -o /dev/null -H "Host: ${LAN_IP}" "http://127.0.0.1:${APP_PORT}/healthz/"; then
    siap=1
    break
  fi
  sleep 1
done
if [ "$siap" -ne 1 ]; then
  echo "!! Aplikasi belum merespons di 127.0.0.1:${APP_PORT}. Lihat: journalctl -u simpan-surat -n 50 --no-pager"
fi

echo "==> [6/6] Verifikasi lewat Nginx (Host: ${LAN_IP})"
BODY="$(mktemp)"
KODE="$(curl -s -o "$BODY" -w '%{http_code}' -H "Host: ${LAN_IP}" http://127.0.0.1/healthz/ || true)"
if [ "$KODE" = "200" ]; then
  echo "   OK: http://${LAN_IP}/healthz/ -> HTTP 200"
  cat "$BODY"; echo
else
  echo "   !! HTTP ${KODE:-gagal} dari http://127.0.0.1/healthz/ dengan Host ${LAN_IP}"
  echo "   Respons: $(head -c 300 "$BODY" 2>/dev/null)"
  echo "   Cek: systemctl status nginx simpan-surat --no-pager"
  echo "   Cek: grep -E 'ALLOWED_HOSTS|CSRF_TRUSTED|SECURE_COOKIES' $ENV_FILE"
fi
rm -f "$BODY"

cat <<CATATAN

Selesai. Dari komputer lain di jaringan LAN yang sama, buka:
   http://${LAN_IP}

Uji cepat:
   curl -s http://${LAN_IP}/healthz/

Catatan:
 - Jika muncul 'Connection timed out' dari PC: masalah jaringan/firewall (bukan aplikasi).
   Pastikan PC satu subnet (mis. 192.168.1.x), tidak di WiFi tamu, VPN mati, dan
   server bukan VM mode NAT (gunakan Bridged).
 - Port 8000 tetap internal (hanya 127.0.0.1). Untuk membuka akses langsung :8000 dari LAN
   (tidak disarankan), set GUNICORN_BIND_HOST=0.0.0.0 di .env, ufw allow 8000/tcp,
   lalu systemctl restart simpan-surat.
CATATAN
