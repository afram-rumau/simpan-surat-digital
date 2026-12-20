#!/usr/bin/env bash
# Pemulihan (restore) dari folder backup hasil backup.sh.
# Pemakaian: bash deploy/cloudpanel/restore.sh /path/ke/simpan-surat-YYYYMMDD-HHMMSS --ya
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$APP_DIR"

SUMBER="${1:-}"
KONFIRMASI="${2:-}"
if [ -z "$SUMBER" ] || [ ! -d "$SUMBER" ]; then
  echo "Pemakaian: bash deploy/cloudpanel/restore.sh /path/ke/simpan-surat-YYYYMMDD-HHMMSS --ya"
  exit 1
fi
if [ "$KONFIRMASI" != "--ya" ]; then
  echo "!! Restore akan MENIMPA database dan penyimpanan privat saat ini."
  echo "   Jalankan ulang dengan argumen --ya bila Anda yakin."
  exit 1
fi

set -a
# shellcheck disable=SC1091
. ./.env
set +a
PRIVATE_DIR="${PRIVATE_STORAGE_ROOT:-$APP_DIR/storage/private}"
BRANDING_DIR="${BRANDING_STORAGE_ROOT:-$APP_DIR/storage/branding}"

KERJA="$(mktemp -d)"
trap 'rm -rf "$KERJA"' EXIT

siapkan() {
  local nama="$1"
  if [ -f "${SUMBER}/${nama}.gpg" ]; then
    if [ -n "${BACKUP_GPG_PASSPHRASE_FILE:-}" ]; then
      gpg --batch --yes --decrypt --passphrase-file "$BACKUP_GPG_PASSPHRASE_FILE" \
        --output "${KERJA}/${nama}" "${SUMBER}/${nama}.gpg"
    else
      gpg --batch --yes --decrypt --output "${KERJA}/${nama}" "${SUMBER}/${nama}.gpg"
    fi
    echo "${KERJA}/${nama}"
  else
    echo "${SUMBER}/${nama}"
  fi
}

DB_SQL="$(siapkan database.sql.gz)"
PENYIMPANAN="$(siapkan penyimpanan.tar.gz)"

echo "==> [1/2] Restore database ${DB_NAME}"
gunzip -c "$DB_SQL" | mysql -h "${DB_HOST:-127.0.0.1}" -P "${DB_PORT:-3306}" -u "$DB_USER" -p"$DB_PASSWORD" "$DB_NAME"

echo "==> [2/2] Restore penyimpanan privat"
mkdir -p "$PRIVATE_DIR" "$BRANDING_DIR"
tar -xzf "$PENYIMPANAN" -C /

echo "Restore selesai. Muat ulang layanan: sudo systemctl restart simpan-surat simpan-surat-worker"
echo "Lalu verifikasi /healthz/ dan buka beberapa arsip."
