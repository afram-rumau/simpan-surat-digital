# Panduan Instalasi dari Nol — Simpan Surat Digital
## untuk pemula, di server baru dengan CloudPanel

**Domain:** `https://arsip.stkiphermontimika.ac.id`
**Repositori:** `https://github.com/afram-rumau/simpan-surat-digital`
**Ringkasan aplikasi:** Django 5.2 (Python 3.12+) + MySQL/MariaDB, dijalankan oleh Gunicorn (systemd) di belakang Nginx milik CloudPanel.

> **Cara memakai panduan ini:** kerjakan **berurutan dari Langkah 1 sampai 16**. Setiap
> perintah dituliskan apa adanya — salin-tempel (copy-paste). Bagian yang perlu Anda ganti
> ditandai dengan `IP_SERVER`, `SandiKuatAnda123`, dsb.
>
> **Dua jenis sesi SSH:**
> - 🟦 **Sesi SITE USER** — login sebagai `stkiphermontimika-arsip` (Site User yang dibuat CloudPanel). Semua perintah
>   yang tidak diawali `sudo` dijalankan di sini.
> - 🟥 **Sesi ROOT** — login sebagai `root` (atau user yang punya `sudo`). Semua perintah
>   yang diawali `sudo` / instalasi paket sistem dijalankan di sini.
>
> Jangan jalankan `install.sh` dengan `sudo`/root — cukup sebagai site user.

---

## Daftar Isi

0. [Gambaran besar & yang perlu disiapkan](#0-gambaran-besar--yang-perlu-disiapkan)
1. [Arahkan domain ke server (DNS)](#1-arahkan-domain-ke-server-dns)
2. [Masuk ke CloudPanel & buat database](#2-masuk-ke-cloudpanel--buat-database)
3. [Buat Python Site di CloudPanel](#3-buat-python-site-di-cloudpanel)
4. [Login SSH & pasang paket sistem](#4-login-ssh--pasang-paket-sistem)
5. [Ambil kode aplikasi dari GitHub](#5-ambil-kode-aplikasi-dari-github)
6. [Buat berkas konfigurasi `.env`](#6-buat-berkas-konfigurasi-env)
7. [Jalankan skrip instalasi](#7-jalankan-skrip-instalasi)
8. [Buat akun Administrator pertama](#8-buat-akun-administrator-pertama)
9. [Pasang layanan systemd (Gunicorn + worker)](#9-pasang-layanan-systemd-gunicorn--worker)
10. [Atur Vhost Nginx](#10-atur-vhost-nginx)
11. [Pasang sertifikat SSL (HTTPS)](#11-pasang-sertifikat-ssl-https)
12. [Pasang ClamAV (pemindai antivirus)](#12-pasang-clamav-pemindai-antivirus)
13. [Aktifkan login Google (opsional)](#13-aktifkan-login-google-opsional)
14. [Backup otomatis mingguan](#14-backup-otomatis-mingguan)
15. [Cek akhir: daftar verifikasi](#15-cek-akhir-daftar-verifikasi)
16. [Cara memperbarui aplikasi](#16-cara-memperbarui-aplikasi)
17. [Troubleshooting (kalau ada masalah)](#17-troubleshooting-kalau-ada-masalah)
18. [Lampiran: daftar perintah penting](#18-lampiran-daftar-perintah-penting)

---

## 0. Gambaran besar & yang perlu disiapkan

Alur aplikasi setelah selesai:

```
Pengunjung (browser)
   │  https://arsip.stkiphermontimika.ac.id
   ▼
Nginx CloudPanel (port 80/443, SSL Let's Encrypt)
   │  meneruskan ke 127.0.0.1:8000
   ▼
Gunicorn (systemd: simpan-surat.service)  ──► Django (Simpan Surat Digital)
   │
   ├──► MySQL/MariaDB  (database simpan_surat)
   ├──► ClamAV clamd   (127.0.0.1:3310, pemindai antivirus)
   └──► scan_worker    (systemd: simpan-surat-worker.service, antrean pemindaian)

Berkas lampiran disimpan di luar folder web:
/home/stkiphermontimika-arsip/data/simpan-surat/private
/home/stkiphermontimika-arsip/data/simpan-surat/branding
```

**Yang harus Anda siapkan sebelum mulai:**

| Kebutuhan | Keterangan |
|---|---|
| Server baru | Ubuntu 24.04 (disarankan), **CloudPanel v2 sudah terpasang**, akses `https://IP_SERVER:8443` |
| Akses root / `sudo` | Untuk memasang paket sistem (Python dev, ClamAV) dan systemd. Minta ke penyedia VPS bila belum ada |
| Akses panel DNS domain | Untuk menambah record `arsip` → IP server (mis. di Cloudflare / registrar) |
| Beban akhir | Harus bisa login SSH sebagai `stkiphermontimika-arsip` (password dibuat saat Langkah 3) |
| (Opsional) Google Cloud Console | Hanya jika ingin tombol "Masuk dengan Google" |
| (Opsional) Tujuan backup | Disk eksternal / NFS / SMB untuk cadangan mingguan |

**Istilah singkat:**
- **SSH** = cara masuk ke server lewat teks. Di Windows buka aplikasi **PowerShell** (tekan tombol Windows, ketik `powershell`, Enter), lalu jalankan `ssh nama@IP_SERVER`.
- **nano** = editor teks sederhana di terminal. Simpan: `Ctrl+O` lalu `Enter`. Keluar: `Ctrl+X`.
- **systemd** = pengelola layanan latar belakang Linux (supaya aplikasi tetap jalan walau Anda logout).

---

## 1. Arahkan domain ke server (DNS)

1. Login ke panel DNS domain **stkiphermontimika.ac.id** (Cloudflare, Niagahoster, atau registrar lain).
2. Tambahkan record berikut:

   | Type | Name / Host | Value / Target | TTL |
   |---|---|---|---|
   | `A` | `arsip` | `IP_SERVER` (IPv4 server CloudPanel) | Auto / 300 |

   Ini membuat `arsip.stkiphermontimika.ac.id` menunjuk ke server Anda. Jika memakai Cloudflare,
   **matikan dulu proxy (awan oranye → abu-abu / DNS only)** sampai SSL Let's Encrypt di Langkah 11
   berhasil.
3. Tunggu 5–30 menit, lalu periksa dari komputer Anda (PowerShell / CMD):

   ```powershell
   nslookup arsip.stkiphermontimika.ac.id
   ```

   Pastikan hasilnya menunjukkan **IP server** Anda. Jangan lanjut ke SSL sebelum domain sudah
   mengarah ke server.

---

## 2. Masuk ke CloudPanel & buat database

1. Buka browser: `https://IP_SERVER:8443` → login sebagai admin CloudPanel.
2. Menu kiri: **Databases** → tombol **+ Add Database**.
3. Isi:
   - **Database Name:** `simpan_surat`
   - **Database User:** `simpan_surat`
   - **Password:** klik ikon untuk membuat sandi kuat, lalu **salin dan simpan** di catatan aman.

   > Catat persis: nama database, nama user, dan password. Nanti dimasukkan ke `.env`.
   > Jika CloudPanel menolak nama yang sama untuk database & user, gunakan nama user lain
   > (mis. `simpan_surat_usr`) dan catat.

4. Klik **Add Database**.

---

## 3. Buat Python Site di CloudPanel

1. Menu kiri: **Sites** → **+ Add Site** → pilih **Create a Python Site**.
2. Isi formulir:

   | Kolom | Nilai |
   |---|---|
   | Domain Name | `arsip.stkiphermontimika.ac.id` |
   | Python Version | `3.12` (atau versi 3.12+ yang tersedia) |
   | App Port | `8000` |
   | Site User | `stkiphermontimika-arsip` (nama yang dibuat CloudPanel di server ini) |
   | Password | sandi kuat untuk user SSH `stkiphermontimika-arsip` — **salin & simpan** |

   > **Penting:** CloudPanel bisa membuat nama Site User sendiri (mis. dari nama domain,
   > seperti `stkiphermontimika-arsip`). Cek di menu **Sites** atau dengan `ls /home`.
   > Jika Site User di server Anda berbeda, **ganti semua tulisan `stkiphermontimika-arsip`
   > di seluruh panduan ini** dengan nama tersebut. Pastikan argumen pertama
   > `setup-systemd.sh` di Langkah 9 memakai Site User yang sama — bila salah, layanan
   > tidak bisa membaca `.env` (`Permission denied`).

3. Klik **Create Site**. CloudPanel akan membuat:
   - folder aplikasi: `/home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id`
   - user Linux `stkiphermontimika-arsip`
   - vhost Nginx yang meneruskan trafik ke `127.0.0.1:8000`

> **Catatan:** App Port `8000` harus sama dengan `APP_PORT=8000` di `.env` dan argumen
> terakhir saat menjalankan `setup-systemd.sh` (Langkah 9). Jika port 8000 sudah dipakai
> aplikasi lain, pilih port lain (mis. `8001`) dan konsisten di ketiga tempat itu.

---

## 4. Login SSH & pasang paket sistem

### 4a. Buka dua sesi SSH

Dari PowerShell / Terminal di komputer Anda:

```powershell
# Sesi SITE USER (dipakai untuk perintah aplikasi)
ssh stkiphermontimika-arsip@IP_SERVER

# Sesi ROOT (buka jendela PowerShell baru, dipakai untuk paket sistem & systemd)
ssh root@IP_SERVER
```

Saat pertama kali login, ketik `yes` bila muncul pertanyaan *fingerprint*, lalu masukkan
password. Di sesi SSH tampilan terminal akan berubah menjadi seperti `stkiphermontimika-arsip@server:~$`.

> Jika `root@IP_SERVER` ditolak, login sebagai user sudo Anda, atau minta penyedia VPS
> mengaktifkan akses root.

### 4b. Di sesi ROOT 🟥 — pasang paket yang dibutuhkan sistem

```bash
apt update
apt install -y python3-venv python3-dev default-libmysqlclient-dev build-essential \
  pkg-config libjpeg-dev zlib1g-dev libxml2-dev libxslt1-dev git curl
```

Cek Python:

```bash
python3 --version
```

Harus menampilkan `Python 3.12.x` (atau lebih baru). Jika muncul pesan untuk memasang
`python3.12-venv`, jalankan `apt install -y python3.12-venv`.

> Paket-paket ini hanya dipasang sekali di awal. Fungsinya: `python3-dev` +
> `default-libmysqlclient-dev` untuk mengompilasi penggerak MySQL (`mysqlclient`),
> `libjpeg-dev`/`zlib1g-dev` untuk Pillow, `git` untuk mengambil kode dari GitHub.

---

## 5. Ambil kode aplikasi dari GitHub

Di sesi **SITE USER** 🟦:

```bash
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
ls -la
```

Jika folder masih kosong (atau hanya berisi file bawaan CloudPanel seperti `index.html`),
jalankan:

```bash
git clone https://github.com/afram-rumau/simpan-surat-digital.git .
```

Jika muncul pesan *"destination path '.' already exists and is not empty"* (karena ada file
bawaan CloudPanel), gunakan cara ini:

```bash
git clone https://github.com/afram-rumau/simpan-surat-digital.git app-tmp
cp -r app-tmp/. .
rm -rf app-tmp
```

Verifikasi isi folder:

```bash
ls
```

Anda harus melihat `manage.py`, `requirements.txt`, `deploy`, `apps`, `config`, `templates`,
`static`, dan `docs`.

---

## 6. Buat berkas konfigurasi `.env`

Masih di sesi **SITE USER** 🟦, di folder aplikasi:

```bash
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
cp deploy/cloudpanel/.env.example .env
chmod 600 .env
```

Buat **SECRET KEY** acak (salin hasilnya):

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Buka `.env` untuk diedit:

```bash
nano .env
```

Ganti nilainya sehingga menjadi seperti di bawah ini. **Jangan menghapus baris lain**, cukup
ubah nilai setelah tanda `=`:

```dotenv
DJANGO_SETTINGS_MODULE=config.settings.prod
DJANGO_SECRET_KEY=<tempel hasil perintah secrets di atas>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=arsip.stkiphermontimika.ac.id
DJANGO_CSRF_TRUSTED_ORIGINS=https://arsip.stkiphermontimika.ac.id

DB_NAME=simpan_surat
DB_USER=simpan_surat
DB_PASSWORD=<password database dari Langkah 2>
DB_HOST=127.0.0.1
DB_PORT=3306

APP_PORT=8000
GUNICORN_WORKERS=3
GUNICORN_THREADS=2

PRIVATE_STORAGE_ROOT=/home/stkiphermontimika-arsip/data/simpan-surat/private
BRANDING_STORAGE_ROOT=/home/stkiphermontimika-arsip/data/simpan-surat/branding

LAMPIRAN_MAKS_TOTAL_BYTES=1073741824
UPLOAD_CHUNK_MAX_BYTES=8388608
SCAN_BACKEND=clamd
SCAN_INLINE=0
CLAMD_HOST=127.0.0.1
CLAMD_PORT=3310
CLAMSCAN_BIN=clamscan

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

# Opsional — aktifkan 4 baris ini agar akun admin dibuat otomatis oleh install.sh
ADMIN_USERNAME=admin
ADMIN_EMAIL=admin@stkiphermontimika.ac.id
ADMIN_PASSWORD=<password admin pilihan Anda, minimal 8 karakter>
ADMIN_NAMA=Administrator
```

Simpan: `Ctrl+O` → `Enter` → keluar `Ctrl+X`.

**Penting:**
- `.env` berisi rahasia. Jangan pernah dibagikan atau di-commit ke GitHub (sudah masuk `.gitignore`).
- `SCAN_BACKEND` **wajib** `clamd` (atau `clamscan`) di produksi; `dev-noop` akan ditolak.
- `PRIVATE_STORAGE_ROOT` sengaja di luar folder `htdocs` agar lampiran tidak bisa diakses
  langsung lewat web. Pastikan path-nya memakai nama Site User yang benar.
- Jika Site User Anda bukan `stkiphermontimika-arsip`, ganti `/home/stkiphermontimika-arsip/...` sesuai Site User.

---

## 7. Jalankan skrip instalasi

Masih di sesi **SITE USER** 🟦, di folder aplikasi:

```bash
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
bash deploy/cloudpanel/install.sh
```

Skrip ini mengerjakan (otomatis, ±2–5 menit tergantung internet):

1. Membuat virtualenv `venv/` dan memasang semua dependensi Python (`requirements.txt`).
2. Memuat `.env` dan memastikan memakai **settings produksi**.
3. Membuat folder penyimpanan privat & branding.
4. Menjalankan migrasi database (`migrate`).
5. Mengumpulkan berkas statis (`collectstatic`) termasuk manifest WhiteNoise.
6. Membuat tabel cache, memeriksa konfigurasi (`check`), dan membuat akun admin bila
   `ADMIN_*` diisi.

Tanda berhasil: muncul pesan `Instalasi selesai.` dan tidak ada tulisan `Traceback` / `Error`.

> **Jangan jalankan skrip ini dengan `sudo`.** Semua file di folder aplikasi harus milik
> user `stkiphermontimika-arsip`. Jika pernah terlanjur dijalankan sebagai root, perbaiki dengan:
> `sudo chown -R stkiphermontimika-arsip:stkiphermontimika-arsip /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id /home/stkiphermontimika-arsip/data`

**Jika gagal di tengah jalan:** baca pesan galatnya, perbaiki (lihat bagian Troubleshooting),
lalu jalankan ulang `bash deploy/cloudpanel/install.sh` — skripnya aman diulang.

---

## 8. Buat akun Administrator pertama

Jika Anda mengisi `ADMIN_*` di `.env` pada Langkah 6, akun admin **sudah dibuat** oleh
`install.sh`. Lewati ke Langkah 9.

Jika tidak mengisi `ADMIN_*`, buat manual di sesi **SITE USER** 🟦:

```bash
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py buat_admin \
  --username admin \
  --email admin@stkiphermontimika.ac.id \
  --password 'SandiKuatAnda123' \
  --nama "Administrator"
```

Ganti `SandiKuatAnda123` dengan sandi kuat Anda sendiri (minimal 8 karakter). Setelah
login pertama, sebaiknya jangan simpan `ADMIN_PASSWORD` di `.env` lagi — beri tanda `#` di
depannya untuk menonaktifkan baris tersebut.

---

## 9. Pasang layanan systemd (Gunicorn + worker)

Layanan ini membuat aplikasi (Gunicorn di `127.0.0.1:8000`) dan worker pemindaian antivirus
(`scan_worker`) berjalan otomatis dan tetap hidup setelah reboot.

Di sesi **ROOT** 🟥:

```bash
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
sudo bash deploy/cloudpanel/setup-systemd.sh stkiphermontimika-arsip arsip.stkiphermontimika.ac.id 8000
```

Tiga argumen itu artinya: `<site_user> <domain> <app_port>` — sesuaikan bila berbeda.

Cek status (keduanya harus `active (running)`):

```bash
systemctl status simpan-surat simpan-surat-worker --no-pager
```

Lihat log langsung (keluar dengan `Ctrl+C`):

```bash
journalctl -u simpan-surat -u simpan-surat-worker -f
```

Uji lokal dari server (sebelum Nginx diatur ulang):

```bash
curl -s -H "Host: arsip.stkiphermontimika.ac.id" http://127.0.0.1:8000/healthz/
```

Hasil yang diharapkan: sesuatu seperti `{"status": "ok", "db": "ok", ...}`.

> Jika Gunicorn gagal start, lihat `journalctl -u simpan-surat -n 50 --no-pager`. Penyebab
> paling umum: `.env` salah (password DB, `SCAN_BACKEND`), atau `SECRET_KEY` terlalu pendek.

---

## 10. Atur Vhost Nginx

Aplikasi mengunggah lampiran per potongan ±4 MB, jadi batas ukuran body Nginx perlu
dinaikkan.

1. CloudPanel → **Sites** → klik `arsip.stkiphermontimika.ac.id`.
2. Buka tab/tautan **Vhost**.
3. Di dalam blok `server { ... }` (di bagian mana pun yang masih di dalam `server { }`),
   tambahkan satu baris:

   ```nginx
   client_max_body_size 20m;
   ```

4. Klik **Save**.

CloudPanel akan memvalidasi sintaks Nginx; jika salah, perubahan dibatalkan otomatis.

Pastikan juga vhost Python Site tersebut sudah memiliki `proxy_pass http://127.0.0.1:8000;`
(CloudPanel membuatnya otomatis saat Langkah 3 — tidak perlu diubah).

---

## 11. Pasang sertifikat SSL (HTTPS)

1. CloudPanel → **Sites** → `arsip.stkiphermontimika.ac.id` → **SSL/TLS**.
2. **Actions** → **New Let's Encrypt Certificate**.
3. Isi email Anda, centang persetujuan, klik **Create Certificate**.

Setelah selesai, uji di browser:

- `https://arsip.stkiphermontimika.ac.id/healthz/` → tampil `{"status": "ok", "db": "ok", ...}`
- `https://arsip.stkiphermontimika.ac.id/` → halaman login **Simpan Surat Digital**

Login memakai akun Administrator dari Langkah 8.

> Jika Let's Encrypt gagal: pastikan DNS (Langkah 1) sudah benar, port 80 & 443 terbuka di
> firewall server, dan Cloudflare proxy dimatikan sementara (DNS only).

---

## 12. Pasang ClamAV (pemindai antivirus)

Aplikasi **wajib** memindai lampiran. Selama ClamAV belum tersedia, lampiran berstatus
**Karantina** dan tidak bisa diunduh.

### 12a. Pasang & konfigurasi (sesi ROOT 🟥)

```bash
sudo apt install -y clamav clamav-daemon
sudo systemctl stop clamav-freshclam || true
sudo freshclam
sudo systemctl start clamav-freshclam

# Aktifkan TCP lokal port 3310 sesuai .env (CLAMD_HOST/CLAMD_PORT)
sudo sed -i 's/^#\?TCPSocket .*/TCPSocket 3310/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?TCPAddr .*/TCPAddr 127.0.0.1/' /etc/clamav/clamd.conf
# Batas ukuran pemindaian (lampiran maksimal 1 GB)
sudo sed -i 's/^#\?MaxFileSize .*/MaxFileSize 1100M/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?MaxScanSize .*/MaxScanSize 1100M/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?StreamMaxLength .*/StreamMaxLength 1100M/' /etc/clamav/clamd.conf
sudo systemctl restart clamav-daemon
sudo systemctl enable clamav-daemon clamav-freshclam
```

> `freshclam` pertama kali bisa memakan waktu beberapa menit untuk mengunduh definisi virus.
> Jika `freshclam` gagal karena kunci lama, jalankan `sudo freshclam` sekali lagi.

### 12b. Verifikasi

```bash
sudo systemctl status clamav-daemon --no-pager
clamdscan --ping 1
```

`clamdscan --ping 1` harus menjawab `PONG`. (Alternatif: `printf 'zPING\0' | nc -w 3 127.0.0.1 3310` → `PONG`.)

Lalu di aplikasi: login sebagai Administrator → **Pengaturan & Branding** → pastikan
**Status Pemindai: Tersedia**. Worker `simpan-surat-worker` akan otomatis memproses
lampiran yang tertunda.

---

## 13. Aktifkan login Google (opsional)

1. Buka [Google Cloud Console](https://console.cloud.google.com/) → buat/pilih project.
2. **APIs & Services → OAuth consent screen**:
   - Pilih **External** (atau **Internal** jika memakai Google Workspace kampus).
   - Nama aplikasi: `Simpan Surat Digital`, isi email dukungan.
   - Tambahkan scope `email`, `profile`, `openid`.
   - Jika status masih *Testing*, tambahkan akun-akun kampus sebagai **test users**.
3. **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Web application**
   - Name: `Simpan Surat Digital`
   - **Authorized redirect URIs** (persis seperti ini):
     `https://arsip.stkiphermontimika.ac.id/auth/google/callback/`
4. Salin **Client ID** dan **Client secret** ke `.env` di sesi **SITE USER** 🟦:

   ```bash
   cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
   nano .env
   ```

   ```dotenv
   GOOGLE_CLIENT_ID=xxxxxxxx.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxx
   ```

   Simpan (`Ctrl+O`, `Enter`, `Ctrl+X`).

5. Restart layanan (sesi ROOT 🟥):

   ```bash
   sudo systemctl restart simpan-surat simpan-surat-worker
   ```

6. Di aplikasi: login Administrator → **Pengaturan & Branding → Masuk dengan Google** →
   centang **Aktifkan tombol "Masuk dengan Google"** → **Simpan Pengaturan Google**.
7. Uji: logout → halaman login menampilkan tombol **Masuk dengan Google**. Hanya email yang
   sudah terdaftar & aktif sebagai pengguna yang bisa masuk lewat Google (tanpa registrasi
   otomatis).

---

## 14. Backup otomatis mingguan

1. Siapkan folder tujuan backup **di luar server utama** (disk eksternal / NFS / SMB / backup
   storage), contoh `/mnt/backup-kampus/simpan-surat`. Pastikan bisa ditulis oleh user
   `stkiphermontimika-arsip` (atau buat foldernya dan `sudo chown stkiphermontimika-arsip:stkiphermontimika-arsip ...`).
2. Di sesi **SITE USER** 🟦:

   ```bash
   cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
   cp deploy/cloudpanel/backup.env.example deploy/cloudpanel/backup.env
   chmod 600 deploy/cloudpanel/backup.env
   nano deploy/cloudpanel/backup.env
   ```

   Isi minimal:

   ```dotenv
   BACKUP_DIR=/mnt/backup-kampus/simpan-surat
   BACKUP_KEEP=4
   ```

   (Sangat disarankan mengaktifkan enkripsi GPG — lihat komentar di berkas contoh.)

3. Uji backup manual:

   ```bash
   bash deploy/cloudpanel/backup.sh
   ```

   Pastikan muncul `Backup selesai` dan folder `simpan-surat-YYYYMMDD-HHMMSS` berisi
   `database.sql.gz` (atau `.gpg`) dan `penyimpanan.tar.gz` (atau `.gpg`).

4. Tambahkan jadwal cron (setiap Minggu 02:00):

   ```bash
   crontab -e
   ```

   Pilih editor `nano` jika ditanya, lalu tambahkan baris berikut di paling bawah:

   ```cron
   0 2 * * 0 cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id && /bin/bash deploy/cloudpanel/backup.sh >> /home/stkiphermontimika-arsip/logs/backup.log 2>&1
   15 1 * * * cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id && DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py bersihkan_unggahan >> /home/stkiphermontimika-arsip/logs/bersihkan.log 2>&1
   ```

   Simpan, lalu cek: `crontab -l`.

5. Panduan pemulihan (restore) ada di `docs/OPERATIONS.md`.

---

## 15. Cek akhir: daftar verifikasi

Centang semuanya sebelum aplikasi dinyatakan siap dipakai:

- [ ] `https://arsip.stkiphermontimika.ac.id/healthz/` → `{"status": "ok", "db": "ok", ...}`
- [ ] Halaman login tampil rapi (CSS, logo, font terlihat benar — bukan halaman putih tanpa gaya)
- [ ] Login Administrator berhasil
- [ ] Administrator bisa menambah **Pengguna** baru
- [ ] Administrator bisa membuat **Kategori** lalu **Surat** baru
- [ ] Unggah lampiran kecil (mis. PDF < 5 MB) → status berubah menjadi **Bersih** setelah dipindai
- [ ] Unduh & pratinjau lampiran berhasil
- [ ] **Pengaturan & Branding** menampilkan **Status Pemindai: Tersedia**
- [ ] `systemctl status simpan-surat simpan-surat-worker` → keduanya `active (running)`
- [ ] `sudo systemctl reboot` lalu setelah server hidup kembali, aplikasi kembali normal
      (membuktikan layanan aktif otomatis)
- [ ] Backup manual berhasil dan berkas ada di folder `BACKUP_DIR`
- [ ] Sertifikat SSL aktif (ikon gembok di browser), HTTP otomatis diarahkan ke HTTPS

---

## 16. Cara memperbarui aplikasi

Jika ada perubahan kode di GitHub:

Di sesi **SITE USER** 🟦:

```bash
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
git pull
bash deploy/cloudpanel/install.sh
```

Di sesi **ROOT** 🟥:

```bash
sudo systemctl restart simpan-surat simpan-surat-worker
```

Lalu cek lagi `https://arsip.stkiphermontimika.ac.id/healthz/` dan login.

> Selalu backup dulu sebelum update besar: `bash deploy/cloudpanel/backup.sh`.

---

## 17. Troubleshooting (kalau ada masalah)

| Gejala | Kemungkinan penyebab & solusi |
|---|---|
| **502 Bad Gateway** di browser | Gunicorn mati atau port tidak cocok. Cek `systemctl status simpan-surat` dan `journalctl -u simpan-surat -n 50 --no-pager`. Pastikan `APP_PORT` di `.env` = App Port CloudPanel = argumen `setup-systemd.sh`. |
| **400 Bad Request / DisallowedHost** | `DJANGO_ALLOWED_HOSTS` belum berisi `arsip.stkiphermontimika.ac.id`. Perbaiki `.env`, lalu `sudo systemctl restart simpan-surat`. |
| **403 Forbidden (CSRF verification failed)** saat login/form | `DJANGO_CSRF_TRUSTED_ORIGINS` harus `https://arsip.stkiphermontimika.ac.id` (dengan `https://`, tanpa garis miring akhir). Restart layanan. |
| **500 Internal Server Error** — log menyebut `Missing staticfiles manifest` / `staticfiles.json` | `collectstatic` belum dijalankan dengan settings produksi. Pastikan `.env` berisi `DJANGO_SETTINGS_MODULE=config.settings.prod`, lalu jalankan ulang `bash deploy/cloudpanel/install.sh` dan restart layanan. |
| **CSS/JS tidak termuat** (halaman tanpa gaya) | Jalankan ulang `bash deploy/cloudpanel/install.sh` (untuk `collectstatic`). Pastikan `staticfiles/` terisi. Hard-refresh browser (`Ctrl+F5`). |
| **413 Request Entity Too Large** saat unggah | `client_max_body_size 20m;` belum ada di Vhost Nginx (Langkah 10). |
| **Access denied for user** MySQL | `DB_NAME`/`DB_USER`/`DB_PASSWORD` di `.env` salah, atau database belum dibuat di CloudPanel. Untuk MySQL CloudPanel, `DB_HOST=127.0.0.1`, `DB_PORT=3306`. |
| Saat `install.sh`: `ConfigError` / `DJANGO_SECRET_KEY produksi wajib` | `DJANGO_SECRET_KEY` masih placeholder atau < 32 karakter. Buat baru dengan `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| Saat `install.sh`: `SCAN_BACKEND=dev-noop ...` | Ganti `SCAN_BACKEND=clamd` di `.env`. |
| `install.sh` gagal saat `pip install mysqlclient` | Paket sistem belum terpasang. Di sesi root jalankan perintah apt di Langkah 4b, lalu ulangi `install.sh`. |
| `install.sh` gagal `Permission denied` | Anda menjalankannya sebagai root/sudo atau folder milik root. Jalankan sebagai `stkiphermontimika-arsip`, dan perbaiki kepemilikan: `sudo chown -R stkiphermontimika-arsip:stkiphermontimika-arsip /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id /home/stkiphermontimika-arsip/data`. |
| Layanan error `Permission denied: .../.env` | Unit systemd memakai Site User yang salah atau `.env` milik root. Jalankan ulang `setup-systemd.sh` dengan Site User yang benar (`stkiphermontimika-arsip`), lalu `chown` folder aplikasi ke site user. |
| `git clone`: *destination path '.' already exists and is not empty* | Pakai cara `app-tmp` di Langkah 5. |
| Lampiran lama berstatus **Karantina** | ClamAV tidak berjalan/tidak terhubung atau worker mati. Cek `systemctl status clamav-daemon simpan-surat-worker`, lalu `clamdscan --ping 1`. Pastikan halaman Pengaturan → Status Pemindai: **Tersedia**. |
| Lampiran ditolak "Tidak dapat diperiksa lengkap" | Berkas melebihi batas ClamAV atau arsip rusak. Pastikan `MaxFileSize`/`MaxScanSize`/`StreamMaxLength` sudah 1100M (Langkah 12) lalu restart `clamav-daemon`. |
| **Redirect URI mismatch** saat login Google | Daftarkan persis `https://arsip.stkiphermontimika.ac.id/auth/google/callback/` di Google Cloud Console (https, tanpa garis miring tambahan di akhir). |
| Let's Encrypt gagal | DNS belum mengarah ke IP server / belum propagasi; Cloudflare proxy masih aktif (matikan sementara); port 80/443 tertutup. |
| Form login gagal "CSRF cookie not set" | Pastikan akses lewat `https://` (bukan `http://`), dan `DJANGO_CSRF_TRUSTED_ORIGINS` benar. |
| Perubahan `.env` tidak berpengaruh | `.env` hanya dibaca saat layanan start. Jalankan `sudo systemctl restart simpan-surat simpan-surat-worker`. |

**Perintah diagnosis cepat (sesi ROOT 🟥):**

```bash
systemctl status simpan-surat simpan-surat-worker --no-pager
journalctl -u simpan-surat -n 100 --no-pager
journalctl -u simpan-surat-worker -n 100 --no-pager
tail -n 100 /home/stkiphermontimika-arsip/logs/error.log 2>/dev/null
```

---

## 18. Lampiran: daftar perintah penting

```bash
# == SITE USER (stkiphermontimika-arsip) ==
cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id   # folder aplikasi
bash deploy/cloudpanel/install.sh                            # install/update aplikasi
bash deploy/cloudpanel/backup.sh                             # backup manual
nano .env                                                    # edit konfigurasi
crontab -l                                                   # lihat jadwal cron

# Buat admin manual (settings produksi)
DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py buat_admin \
  --username admin --email admin@stkiphermontimika.ac.id --password 'SandiKuatAnda123' --nama "Administrator"

# == ROOT (sudo) ==
sudo bash /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id/deploy/cloudpanel/setup-systemd.sh \
  stkiphermontimika-arsip arsip.stkiphermontimika.ac.id 8000
sudo systemctl restart simpan-surat simpan-surat-worker         # restart aplikasi
systemctl status simpan-surat simpan-surat-worker --no-pager    # cek status
journalctl -u simpan-surat -f                                   # lihat log langsung
clamdscan --ping 1                                              # cek ClamAV
```

**Alamat & kunci penting:**

| Hal | Nilai |
|---|---|
| URL aplikasi | `https://arsip.stkiphermontimika.ac.id` |
| Health check | `https://arsip.stkiphermontimika.ac.id/healthz/` |
| Folder aplikasi | `/home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id` |
| Penyimpanan lampiran | `/home/stkiphermontimika-arsip/data/simpan-surat/private` |
| Branding (logo) | `/home/stkiphermontimika-arsip/data/simpan-surat/branding` |
| File konfigurasi | `/home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id/.env` |
| Layanan | `simpan-surat` (web) dan `simpan-surat-worker` (pemindai) |
| Port aplikasi internal | `127.0.0.1:8000` |
| Redirect URI Google | `https://arsip.stkiphermontimika.ac.id/auth/google/callback/` |

Panduan ringkas lainnya: `docs/DEPLOYMENT-CLOUDPANEL.md` dan `docs/OPERATIONS.md`.
