# Panduan Deployment — CloudPanel

Panduan langkah demi langkah memasang **Simpan Surat Digital** di server lokal Ubuntu + **CloudPanel v2**
(Nginx, MySQL 8 / MariaDB 10.11+, Python 3.12, systemd) dengan domain `arsip.stkiphermon.web.id`.

> **Server lokal tanpa IP publik?** Ikuti **`docs/PANDUAN-INSTALASI-PEMULA.md`** — panduan
> utamanya memakai **Cloudflare Tunnel** (tanpa IP publik, tanpa Let's Encrypt CloudPanel).
> Dokumen ini tetap berlaku untuk server dengan IP publik / akses langsung Nginx.

> Ringkas: buat database, buat **Python Site** di CloudPanel, unggah kode, isi `.env`,
> jalankan `install.sh`, pasang layanan systemd, sesuaikan vhost, pasang ClamAV, atur Google OAuth,
> lalu backup.

## 0. Prasyarat

- Server Ubuntu 24.04 (disarankan) dengan CloudPanel terpasang dan dapat diakses via `https://IP:8443`.
- Domain/subdomain (mis. `arsip.stkiphermon.web.id`) dengan **A record** mengarah ke IP server.
- Akses SSH sebagai **site user** CloudPanel (dan akses `sudo`/root untuk systemd, ClamAV, vhost).
- Paket sistem untuk kompilasi `mysqlclient` & Pillow (sekali saja, sebagai root):

```bash
sudo apt update
sudo apt install -y python3-venv python3-dev default-libmysqlclient-dev build-essential \
  pkg-config libjpeg-dev zlib1g-dev libxml2-dev libxslt1-dev
```

## 1. Buat Database di CloudPanel

CloudPanel → **Databases → Add Database**:

- Name: `simpan_surat`
- User: `simpan_surat` (atau nama lain), simpan password-nya.

## 2. Buat Python Site di CloudPanel

CloudPanel → **Sites → + Add Site → Create a Python Site**:

- Domain Name: `arsip.stkiphermon.web.id`
- Python Version: **3.12**
- App Port: **8000** (catat; harus sama dengan `APP_PORT` di `.env`)
- Site User: `stkiphermon-arsip` (atau nama yang dibuat CloudPanel), simpan password SSH-nya.

Direktori aplikasi: `/home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id`.

## 3. Unggah Kode Aplikasi

Login SSH sebagai site user, lalu unggah proyek ke direktori aplikasi (via Git, SFTP, atau File Manager CloudPanel).
Contoh dengan Git:

```bash
ssh stkiphermon-arsip@IP_SERVER
cd /home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id
git clone https://github.com/afram-rumau/simpan-surat-digital.git .
# atau ekstrak arsip proyek ke folder ini
```

Pastikan folder `static/css/app.css`, `deploy/`, `manage.py` ada di direktori tersebut.

## 4. Konfigurasi `.env`

```bash
cd /home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id
cp deploy/cloudpanel/.env.example .env
chmod 600 .env
nano .env
```

Isi minimal yang wajib disesuaikan:

| Variabel | Contoh |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
| `DJANGO_SECRET_KEY` | hasil `python3 -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_ALLOWED_HOSTS` | `arsip.stkiphermon.web.id` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://arsip.stkiphermon.web.id` |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` | sesuai langkah 1 |
| `APP_PORT` | `8000` |
| `PRIVATE_STORAGE_ROOT` | `/home/stkiphermon-arsip/data/simpan-surat/private` |
| `BRANDING_STORAGE_ROOT` | `/home/stkiphermon-arsip/data/simpan-surat/branding` |
| `SCAN_BACKEND` | `clamd` (produksi; **jangan** `dev-noop`) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | lihat langkah 9 (boleh diisi nanti) |

Folder penyimpanan privat sengaja **di luar** `htdocs` agar lampiran tidak bisa diakses langsung lewat web.

## 5. Jalankan Skrip Instalasi

```bash
cd /home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id
bash deploy/cloudpanel/install.sh
```

Skrip ini (idempoten, boleh diulang): membuat `venv`, memasang `requirements.txt`, memeriksa `.env`,
membuat folder penyimpanan, menjalankan `migrate`, `collectstatic`, `createcachetable`, dan `check`.

Buat akun Administrator pertama (bila belum diisi `ADMIN_*` di `.env`):

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py buat_admin --username admin --email admin@stkiphermon.web.id --password 'SandiKuatAnda123' --nama "Administrator"
```

Alternatif: isi `ADMIN_USERNAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAMA` di `.env`, lalu jalankan `install.sh` lagi.

## 6. Layanan systemd (Gunicorn + Worker Pemindaian)

Sebagai root/sudo:

```bash
cd /home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id
sudo bash deploy/cloudpanel/setup-systemd.sh stkiphermon-arsip arsip.stkiphermon.web.id 8000
```

Perintah ini menyalin `simpan-surat.service` (Gunicorn di `127.0.0.1:8000`) dan
`simpan-surat-worker.service` (`manage.py scan_worker`) ke `/etc/systemd/system`, lalu `enable --now`.

Cek status & log:

```bash
systemctl status simpan-surat simpan-surat-worker
journalctl -u simpan-surat -u simpan-surat-worker -f
```

## 7. Vhost Nginx CloudPanel

CloudPanel → Sites → pilih situs → **Vhost**. Tambahkan di dalam blok `server { ... }`:

```nginx
client_max_body_size 20m;
```

Simpan. (CloudPanel memvalidasi sintaks Nginx dan otomatis mengembalikan bila salah.)
Ini diperlukan karena unggahan dikirim per potongan ±4 MB.

## 8. SSL (HTTPS)

CloudPanel → Sites → situs → **SSL/TLS → Actions → New Let's Encrypt Certificate**.
Pastikan `https://arsip.stkiphermon.web.id/healthz/` mengembalikan `{"status": "ok", "db": "ok", ...}`.

## 9. Login dengan Google (Google OAuth 2.0)

1. Buka [Google Cloud Console](https://console.cloud.google.com/) → buat/pilih project.
2. **APIs & Services → OAuth consent screen**: pilih *External* (atau *Internal* bila memakai Google Workspace kampus),
   isi nama aplikasi (Simpan Surat Digital), email dukungan, dan tambahkan scope `email`, `profile`, `openid`.
   Tambahkan akun kampus sebagai *test users* bila status masih *Testing*.
3. **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Web application**
   - Name: `Simpan Surat Digital`
   - **Authorized redirect URIs**: `https://arsip.stkiphermon.web.id/auth/google/callback/`
4. Salin **Client ID** dan **Client secret** ke `.env`:

```bash
GOOGLE_CLIENT_ID=xxxxxxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxx
```

5. Muat ulang layanan: `sudo systemctl restart simpan-surat simpan-surat-worker`
6. Login sebagai Administrator → **Pengaturan & Branding → Masuk dengan Google** → centang
   *Aktifkan tombol "Masuk dengan Google"* → **Simpan Pengaturan Google**.
   Alamat Redirect URI juga ditampilkan di halaman ini untuk disalin.
7. Uji: logout, halaman login menampilkan tombol **Masuk dengan Google**. Hanya email yang sudah terdaftar
   sebagai pengguna aktif yang bisa masuk lewat Google (tanpa registrasi otomatis).

## 10. ClamAV (Pemindaian Antivirus)

Lampiran berstatus **Karantina** sampai dipindai ClamAV. Jika ClamAV tidak tersedia, lampiran **tetap
dikarantina** (sesuai kebijakan keamanan) dan halaman Pengaturan menampilkan status pemindai.

Sebagai root:

```bash
sudo apt install -y clamav clamav-daemon
sudo systemctl stop clamav-freshclam || true
sudo freshclam
sudo systemctl start clamav-freshclam

# Aktifkan TCP lokal 3310 untuk clamd (sesuai CLAMD_HOST/CLAMD_PORT di .env)
sudo sed -i 's/^#\?TCPSocket .*/TCPSocket 3310/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?TCPAddr .*/TCPAddr 127.0.0.1/' /etc/clamav/clamd.conf
# Batas ukuran pemindaian (sesuaikan dengan lampiran maks. 1 GB; berkas di atas batas akan DITOLAK otomatis)
sudo sed -i 's/^#\?MaxFileSize .*/MaxFileSize 1100M/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?MaxScanSize .*/MaxScanSize 1100M/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?StreamMaxLength .*/StreamMaxLength 1100M/' /etc/clamav/clamd.conf
sudo systemctl restart clamav-daemon
sudo systemctl enable clamav-daemon clamav-freshclam
```

Verifikasi: `echo ping | nc 127.0.0.1 3310` → `PONG` (atau lihat halaman Pengaturan → Status Pemindai: Tersedia).
Alternatif tanpa TCP: set `SCAN_BACKEND=clamscan` (memanggil biner `clamscan` per berkas).

## 11. Backup Mingguan

1. Siapkan folder tujuan off-site (mount NFS/SMB/disk eksternal), mis. `/mnt/backup-kampus/simpan-surat` (dimiliki site user).
2. Salin konfigurasi & isi:

```bash
cp deploy/cloudpanel/backup.env.example deploy/cloudpanel/backup.env
chmod 600 deploy/cloudpanel/backup.env
nano deploy/cloudpanel/backup.env   # BACKUP_DIR, BACKUP_KEEP=4, BACKUP_GPG_RECIPIENT / BACKUP_GPG_PASSPHRASE_FILE
```

3. Uji manual: `bash deploy/cloudpanel/backup.sh`
4. Tambahkan cron site user (crontab -e) — setiap Minggu 02:00 waktu server:

```cron
0 2 * * 0 cd /home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id && /bin/bash deploy/cloudpanel/backup.sh >> /home/stkiphermon-arsip/logs/backup.log 2>&1
```

5. Uji pemulihan secara berkala: lihat `docs/OPERATIONS.md`.

## 12. Pemantauan

- Health check: `GET https://arsip.stkiphermon.web.id/healthz/` → HTTP 200 `{"status":"ok","db":"ok","waktu":...}`.
- Log aplikasi: `journalctl -u simpan-surat -u simpan-surat-worker -f`.
- Halaman **Pengaturan & Branding** menampilkan kapasitas disk, status pemindai, dan jumlah lampiran karantina.

## 13. Pembaruan (Upgrade)

```bash
cd /home/stkiphermon-arsip/htdocs/arsip.stkiphermon.web.id
git pull            # atau unggah kode baru
bash deploy/cloudpanel/install.sh     # pip install, migrate, collectstatic
sudo systemctl restart simpan-surat simpan-surat-worker
```

## Troubleshooting

| Gejala | Penyebab & solusi |
|---|---|
| **502 Bad Gateway** di browser | Gunicorn mati / port beda. `systemctl status simpan-surat`, `journalctl -u simpan-surat -n 50`, cocokkan `APP_PORT` dengan App Port CloudPanel. |
| **413 Request Entity Too Large** saat unggah | `client_max_body_size 20m;` belum ada di vhost CloudPanel (langkah 7), atau `UPLOAD_CHUNK_MAX_BYTES` < ukuran potongan klien (4 MB). |
| Lampiran lama **Karantina** | ClamAV tidak berjalan/tidak terhubung, atau worker mati. Cek `systemctl status clamav-daemon simpan-surat-worker`; halaman Pengaturan menampilkan status pemindai. |
| **Redirect URI mismatch** saat login Google | URL `https://DOMAIN/auth/google/callback/` belum terdaftar persis (https, tanpa garis miring akhir ganda) di Google Cloud Console. |
| CSS/JS tidak termuat | `collectstatic` belum dijalankan atau `staticfiles/` kosong; jalankan ulang `install.sh` (atau `./venv/bin/python manage.py collectstatic --noinput`). |
| **Access denied for user** MySQL | Kredensial `DB_*` di `.env` salah atau user belum diberi hak ke database di CloudPanel. |
| Error `SCAN_BACKEND=dev-noop` saat start produksi | Produksi menolak `dev-noop`; gunakan `clamd` (atau `clamscan`). |
| Unggahan gagal "Urutan potongan tidak sesuai" | Koneksi terputus di tengah; hapus berkas di daftar unggah lalu unggah ulang. |
| Lampiran ditolak "Tidak dapat diperiksa lengkap" | Berkas melebihi `MaxFileSize`/`MaxScanSize` ClamAV atau arsip rusak. Naikkan batas ClamAV atau minta pengguna mengunggah ulang. |
