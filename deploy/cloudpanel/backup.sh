#!/usr/bin/env bash
# Backup mingguan Simpan Surat Digital: dump MySQL + arsip penyimpanan privat,
# (opsional) dienkripsi GPG, disalin ke BACKUP_DIR, rotasi BACKUP_KEEP salinan terbaru.
# Pemakaian: bash deploy/cloudpanel/backup.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$APP_DIR"

if [ ! -f .env ]; then echo "!! .env tidak ditemukan di $APP_DIR"; exit 1; fi
set -a
# shellcheck disable=SC1091
. ./.env
set +a

BACKUP_CONF="$APP_DIR/deploy/cloudpanel/backup.env"
if [ ! -f "$BACKUP_CONF" ]; then
  echo "!! Salin deploy/cloudpanel/backup.env.example menjadi deploy/cloudpanel/backup.env lalu isi BACKUP_DIR."
  exit 1
fi
# shellcheck disable=SC1090
. "$BACKUP_CONF"

: "${BACKUP_DIR:?BACKUP_DIR wajib diisi di backup.env}"
BACKUP_KEEP="${BACKUP_KEEP:-4}"
PRIVATE_DIR="${PRIVATE_STORAGE_ROOT:-$APP_DIR/storage/private}"
BRANDING_DIR="${BRANDING_STORAGE_ROOT:-$APP_DIR/storage/branding}"

if [ ! -d "$BACKUP_DIR" ]; then
  echo "!! Folder BACKUP_DIR belum ada: $BACKUP_DIR (mount dulu penyimpanan off-site)."
  exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"
NAMA="simpan-surat-${STAMP}"
KERJA="$(mktemp -d)"
trap 'rm -rf "$KERJA"' EXIT
TUJUAN="${BACKUP_DIR}/${NAMA}"
mkdir -p "$TUJUAN"
chmod 700 "$TUJUAN"

echo "==> [1/3] Dump database ${DB_NAME}"
MYCNF="${KERJA}/my.cnf"
umask 077
cat > "$MYCNF" <<EOF
[client]
host=${DB_HOST:-127.0.0.1}
port=${DB_PORT:-3306}
user=${DB_USER}
password=${DB_PASSWORD}
EOF

mysqldump --defaults-extra-file="$MYCNF" --single-transaction --quick --no-tablespaces \
  "${DB_NAME}" | gzip -9 > "${TUJUAN}/database.sql.gz"

echo "==> [2/3] Arsipkan penyimpanan privat & branding"
tar -czf "${TUJUAN}/penyimpanan.tar.gz" \
  $( [ -d "$PRIVATE_DIR" ] && echo "$PRIVATE_DIR" ) \
  $( [ -d "$BRANDING_DIR" ] && echo "$BRANDING_DIR" ) 2>/dev/null || {
    echo "!! Gagal mengarsipkan penyimpanan."; exit 1;
  }

echo "==> [3/3] Enkripsi (bila dikonfigurasi) & rotasi"
if [ -n "${BACKUP_GPG_RECIPIENT:-}" ]; then
  for berkas in "${TUJUAN}/database.sql.gz" "${TUJUAN}/penyimpanan.tar.gz"; do
    gpg --batch --yes --trust-model always --encrypt --recipient "$BACKUP_GPG_RECIPIENT" "$berkas"
    rm -f "$berkas"
  done
elif [ -n "${BACKUP_GPG_PASSPHRASE_FILE:-}" ]; then
  for berkas in "${TUJUAN}/database.sql.gz" "${TUJUAN}/penyimpanan.tar.gz"; do
    gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file "$BACKUP_GPG_PASSPHRASE_FILE" "$berkas"
    rm -f "$berkas"
  done
else
  echo "   (Peringatan: BACKUP_GPG_RECIPIENT / BACKUP_GPG_PASSPHRASE_FILE kosong — cadangan TIDAK terenkripsi.)"
fi

chmod -R go-rwx "$TUJUAN"

# Rotasi: sisakan BACKUP_KEEP salinan terbaru.
cd "$BACKUP_DIR"
ls -1dt simpan-surat-* 2>/dev/null | tail -n +"$((BACKUP_KEEP + 1))" | while read -r lama; do
  rm -rf -- "$lama"
done
cd "$APP_DIR"

echo "Backup selesai: ${TUJUAN}"
ls -lh "$TUJUAN"
