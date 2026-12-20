# Panduan Instalasi dari Nol — Simpan Surat Digital
## Domain `arsip.stkiphermon.web.id` · Server lokal + CloudPanel + Cloudflare Tunnel (untuk pemula)

**Domain:** `https://arsip.stkiphermon.web.id`
**Repositori:** `https://github.com/afram-rumau/simpan-surat-digital`
**Aplikasi:** Django 5.2 (Python 3.12+) + MySQL/MariaDB, dijalankan Gunicorn (systemd) di port `127.0.0.1:8000`.

> **Revisi penting dalam panduan ini:**
> - Server berada di **jaringan lokal** (IP privat, mis. `192.168.1.100`), jadi tidak bisa diakses
>   langsung dari internet. Akses publik memakai **Cloudflare Tunnel** — tanpa IP publik,
>   tanpa port forwarding, dan **tanpa Let's Encrypt CloudPanel** (HTTPS ditangani Cloudflare).
> - **Site User** CloudPanel di server ini adalah **`simpan-surat`**. Nama ini dipakai di
>   seluruh panduan. Jika CloudPanel membuat nama lain (cek `ls /home`), ganti semua tulisan
>   `simpan-surat` dengan nama tersebut — terutama argumen `setup-systemd.sh` dan path
>   di `.env`. Salah Site User = error `Permission denied: .../.env`.
> - **Jika aplikasi sudah terpasang di domain lama** (`arsip.stkiphermontimika.ac.id`,
>   Site User `stkiphermontimika-arsip`): Anda tidak harus mengulang dari nol — lihat
>   **Lampiran B**.
> - Jika memakai **IP publik + port forwarding** (bukan tunnel), lihat **Lampiran C**.

> **Cara memakai panduan ini:** kerjakan **berurutan dari Tahap 0 sampai 15**. Salin-tempel
> perintahnya. Bagian yang perlu diganti ditandai `IP_SERVER`, `SandiKuatAnda123`, dsb.
>
> **Dua jenis sesi SSH:**
> - 🟦 **Sesi SITE USER** — login sebagai `simpan-surat`.
> - 🟥 **Sesi ROOT** — login sebagai `root` (atau user dengan `sudo`).
>
> Jangan jalankan `install.sh` dengan `sudo`/root — cukup sebagai site user.

---

## Daftar Isi

0. [Gambaran besar & yang perlu disiapkan](#0-gambaran-besar--yang-perlu-disiapkan)
1. [Pindahkan domain `stkiphermon.web.id` ke Cloudflare](#1-pindahkan-domain-stkiphermonwebid-ke-cloudflare)
2. [Masuk ke CloudPanel & buat database](#2-masuk-ke-cloudpanel--buat-database)
3. [Buat Python Site untuk `arsip.stkiphermon.web.id`](#3-buat-python-site-untuk-arsipstkiphermonwebid)
4. [Login SSH & pasang paket sistem](#4-login-ssh--pasang-paket-sistem)
5. [Ambil kode aplikasi dari GitHub](#5-ambil-kode-aplikasi-dari-github)
6. [Buat berkas konfigurasi `.env`](#6-buat-berkas-konfigurasi-env)
7. [Jalankan skrip instalasi](#7-jalankan-skrip-instalasi)
8. [Buat akun Administrator pertama](#8-buat-akun-administrator-pertama)
9. [Pasang layanan systemd (Gunicorn + worker)](#9-pasang-layanan-systemd-gunicorn--worker)
10. [Aktifkan Cloudflare Tunnel (HTTPS otomatis)](#10-aktifkan-cloudflare-tunnel-https-otomatis)
11. [Pasang ClamAV (pemindai antivirus)](#11-pasang-clamav-pemindai-antivirus)
12. [Aktifkan login Google (opsional)](#12-aktifkan-login-google-opsional)
13. [Backup otomatis mingguan](#13-backup-otomatis-mingguan)
14. [Cek akhir: daftar verifikasi](#14-cek-akhir-daftar-verifikasi)
15. [Cara memperbarui aplikasi](#15-cara-memperbarui-aplikasi)
16. [Troubleshooting](#16-troubleshooting)
17. [Lampiran A — Daftar perintah & alamat penting](#lampiran-a--daftar-perintah--alamat-penting)
18. [Lampiran B — Pindah domain dari instalasi lama](#lampiran-b--pindah-domain-dari-instalasi-lama)
19. [Lampiran C — Jika memakai IP publik + Let's Encrypt](#lampiran-c--jika-memakai-ip-publik--lets-encrypt)

---

## 0. Gambaran besar & yang perlu disiapkan

Alur aplikasi setelah selesai (Skenario Cloudflare Tunnel):

```
Pengunjung (browser)
   │  https://arsip.stkiphermon.web.id  (HTTPS dari Cloudflare)
   ▼
Cloudflare (DNS + sertifikat HTTPS otomatis)
   │  Cloudflare Tunnel (koneksi keluar dari server lokal)
   ▼
cloudflared (systemd: cloudflared)  di server lokal 192.168.1.100
   │  meneruskan ke http://127.0.0.1:8000
   ▼
Gunicorn (systemd: simpan-surat.service)  ──► Django (Simpan Surat Digital)
   │
   ├──► MySQL/MariaDB  (database simpan_surat)
   ├──► ClamAV clamd   (127.0.0.1:3310, pemindai antivirus)
   └──► scan_worker    (systemd: simpan-surat-worker.service, antrean pemindaian)

Berkas lampiran disimpan di luar folder web:
/home/simpan-surat/data/simpan-surat/private
/home/simpan-surat/data/simpan-surat/branding
```

> Karena server lokal tidak punya IP publik, **Cloudflare Tunnel** adalah cara paling aman &
> sederhana: server hanya membuat koneksi keluar ke Cloudflare, sehingga tidak perlu membuka
> port di router dan tidak perlu IP publik. HTTPS di sisi pengunjung otomatis dari Cloudflare.
> **Langkah SSL Let's Encrypt di CloudPanel tidak diperlukan.**

**Yang harus disiapkan:**

| Kebutuhan | Keterangan |
|---|---|
| Server | Ubuntu 24.04 (disarankan), **CloudPanel v2 terpasang**, diakses di `https://IP_SERVER:8443` / jaringan lokal `192.168.1.100` |
| Akses root / `sudo` | Untuk paket sistem (Python dev, ClamAV, cloudflared) & systemd |
| Akun Cloudflare | Gratis di [dash.cloudflare.com](https://dash.cloudflare.com) |
| Akses nameserver domain `stkiphermon.web.id` | Di registrar atau panel DNS/cPanel tempat domain dikelola |
| (Opsional) Google Cloud Console | Untuk tombol "Masuk dengan Google" |
| (Opsional) Tujuan backup | Disk eksternal / NFS / SMB untuk cadangan mingguan |

**Istilah singkat:**
- **SSH** = masuk ke server lewat teks. Di Windows buka **PowerShell**, lalu `ssh nama@IP_SERVER`.
  Bila server hanya di jaringan lokal, `IP_SERVER` = `192.168.1.100`.
- **nano** = editor teks terminal. Simpan: `Ctrl+O` → `Enter`; keluar: `Ctrl+X`.
- **systemd** = pengelola layanan Linux (agar aplikasi tetap jalan & otomatis hidup setelah reboot).

---

## 1. Pindahkan domain `stkiphermon.web.id` ke Cloudflare

Subdomain `arsip.stkiphermon.web.id` nanti dibuat di dalam Cloudflare (otomatis saat membuat
tunnel). Yang dipindahkan ke Cloudflare adalah **domain utama** `stkiphermon.web.id`.

> ⚠️ **Jika domain dipakai untuk website/email lain, salin SEMUA record DNS dulu** agar tidak
> ada yang mati.

### 1a. Catat DNS lama (dari cPanel / panel DNS registrar)

1. Login ke cPanel / panel DNS domain `stkiphermon.web.id` → **Zone Editor** (atau DNS Zone Editor).
2. Catat semua record: `A`, `AAAA`, `CNAME`, `MX`, `TXT` (SPF/DKIM/DMARC), `SRV`.
   - Terutama **MX & TXT** jika dipakai email, dan **A** untuk `@`, `www`, subdomain lain.

### 1b. Tambahkan domain ke Cloudflare

1. Buka [dash.cloudflare.com](https://dash.cloudflare.com) → login/daftar → **+ Add a site**.
2. Ketik **`stkiphermon.web.id`** (tanpa `arsip.` dan tanpa `www.`) → **Continue**.
3. Pilih plan **Free** → **Continue**.
4. Periksa hasil scan record DNS:
   - Cocokkan dengan catatan 1a; tambahkan yang belum ada (tombol **Add record**).
   - Untuk record email (MX dan host `mail`), biarkan **Proxy status = DNS only (awan abu-abu)**.
   - **Jangan** buat record `arsip` dulu — akan dibuat otomatis oleh tunnel di Tahap 10.
5. Klik **Continue**. Catat **2 nameserver** yang diberikan Cloudflare, contoh:
   ```
   alina.ns.cloudflare.com
   dan.ns.cloudflare.com
   ```

### 1c. Ganti nameserver di registrar

1. Login ke registrar domain `stkiphermon.web.id` (atau menu nameserver panel domain).
2. Ganti nameserver menjadi 2 nameserver Cloudflare di atas; hapus nameserver lama.
3. Simpan, tunggu 5 menit–24 jam sampai dashboard Cloudflare berstatus **Active**.

Cek dari PowerShell:
```powershell
nslookup -type=NS stkiphermon.web.id 1.1.1.1
```
Harus berakhiran `.ns.cloudflare.com`.

> Setelah domain Active, **Zone Editor cPanel tidak lagi mengatur DNS** — semua record
> dikelola di Cloudflare.

---

## 2. Masuk ke CloudPanel & buat database

1. Buka browser: `https://IP_SERVER:8443` → login admin CloudPanel.
2. Menu **Databases** → **+ Add Database**:
   - **Database Name:** `simpan_surat`
   - **Database User:** `simpan_surat`
   - **Password:** buat sandi kuat, **salin & simpan**.
3. Klik **Add Database**.
   - Jika nama user harus berbeda (mis. `simpan_surat_usr`), catat dan pakai di `.env`.
   - Jika database lama sudah ada (`simpan_surat`), Anda bisa memakainya lagi — lihat **Lampiran B**.

---

## 3. Buat Python Site untuk `arsip.stkiphermon.web.id`

CloudPanel → **Sites** → **+ Add Site** → **Create a Python Site**:

| Kolom | Nilai |
|---|---|
| Domain Name | `arsip.stkiphermon.web.id` |
| Python Version | `3.12` (atau 3.12+) |
| App Port | `8000` |
| Site User | `simpan-surat` |
| Password | sandi kuat untuk SSH `simpan-surat` — **salin & simpan** |

> **Catat Site User yang benar-benar dibuat CloudPanel.** Cek dengan `ls /home` di sesi root.
> Jika CloudPanel memakai nama lain (mis. dari nama domain, atau `stkiphermontimika-arsip`
> dari instalasi lama), **ganti semua tulisan `simpan-surat` di seluruh panduan ini**
> dengan nama tersebut — termasuk `PRIVATE_STORAGE_ROOT`, `BRANDING_STORAGE_ROOT`, dan
> argumen pertama `setup-systemd.sh`. Site User yang salah adalah penyebab error
> `PermissionError: .../.env` pada layanan systemd.

CloudPanel membuat:
- folder aplikasi `/home/simpan-surat/htdocs/arsip.stkiphermon.web.id`
- user Linux `simpan-surat`
- vhost Nginx yang meneruskan ke `127.0.0.1:8000` (tidak dipakai tunnel, tapi biarkan)

> **App Port `8000`** harus sama dengan `APP_PORT=8000` di `.env` dan argumen ketiga
> `setup-systemd.sh`. Jika port 8000 sudah dipakai aplikasi lain (mis. instalasi lama),
> pilih port lain (mis. `8001`) dan konsisten di ketiga tempat.
> Cek port terpakai di root: `ss -tulpn | grep 8000`.

---

## 4. Login SSH & pasang paket sistem

### 4a. Buka sesi SSH (PowerShell di komputer Anda)

```powershell
# Sesi SITE USER (perintah aplikasi)
ssh simpan-surat@IP_SERVER

# Sesi ROOT (buka jendela PowerShell baru; perintah paket sistem & systemd)
ssh root@IP_SERVER
```

Untuk server lokal, `IP_SERVER` = `192.168.1.100`. Ketik `yes` bila muncul pertanyaan
fingerprint pertama kali. Jika `root@IP_SERVER` ditolak, login user sudo Anda atau minta
penyedia/admin server.

### 4b. Di sesi ROOT 🟥 — pasang paket sistem (sekali saja)

```bash
apt update
apt install -y python3-venv python3-dev default-libmysqlclient-dev build-essential \
  pkg-config libjpeg-dev zlib1g-dev libxml2-dev libxslt1-dev git curl
python3 --version   # harus Python 3.12.x atau lebih baru
```

Jika muncul saran `python3.12-venv`, jalankan `apt install -y python3.12-venv`.

> Fungsinya: kompilasi `mysqlclient` (`python3-dev` + `default-libmysqlclient-dev`),
> Pillow (`libjpeg-dev`, `zlib1g-dev`), dan `git` untuk clone repo.

---

## 5. Ambil kode aplikasi dari GitHub

Di sesi **SITE USER** 🟦:

```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
ls -la
git clone https://github.com/afram-rumau/simpan-surat-digital.git .
```

Jika muncul *"destination path '.' already exists and is not empty"* (ada file bawaan CloudPanel):

```bash
git clone https://github.com/afram-rumau/simpan-surat-digital.git app-tmp
cp -r app-tmp/. .
rm -rf app-tmp
```

Verifikasi: `ls` harus menampilkan `manage.py`, `requirements.txt`, `deploy`, `apps`,
`config`, `templates`, `static`, `docs`.

> Jika server tidak bisa akses internet ke GitHub, unduh ZIP repo di komputer lalu unggah
> via File Manager CloudPanel / SFTP ke folder aplikasi.

---

## 6. Buat berkas konfigurasi `.env`

Di sesi **SITE USER** 🟦:

```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
cp deploy/cloudpanel/.env.example .env
chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # salin hasilnya
nano .env
```

Isi `.env` (sesuaikan nilai bertanda `<...>`):

```dotenv
DJANGO_SETTINGS_MODULE=config.settings.prod
DJANGO_SECRET_KEY=<tempel hasil secrets di atas>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=arsip.stkiphermon.web.id
DJANGO_CSRF_TRUSTED_ORIGINS=https://arsip.stkiphermon.web.id

DB_NAME=simpan_surat
DB_USER=simpan_surat
DB_PASSWORD=<password database dari Tahap 2>
DB_HOST=127.0.0.1
DB_PORT=3306

APP_PORT=8000
GUNICORN_WORKERS=3
GUNICORN_THREADS=2

PRIVATE_STORAGE_ROOT=/home/simpan-surat/data/simpan-surat/private
BRANDING_STORAGE_ROOT=/home/simpan-surat/data/simpan-surat/branding

LAMPIRAN_MAKS_TOTAL_BYTES=1073741824
UPLOAD_CHUNK_MAX_BYTES=8388608
SCAN_BACKEND=clamd
SCAN_INLINE=0
CLAMD_HOST=127.0.0.1
CLAMD_PORT=3310
CLAMSCAN_BIN=clamscan

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

# Opsional — aktifkan agar akun admin dibuat otomatis oleh install.sh
ADMIN_USERNAME=admin
ADMIN_EMAIL=admin@stkiphermon.web.id
ADMIN_PASSWORD=<password admin pilihan Anda, minimal 8 karakter>
ADMIN_NAMA=Administrator
```

Simpan: `Ctrl+O` → `Enter` → keluar `Ctrl+X`.

**Penting:**
- `.env` rahasia — jangan dibagikan/di-commit (sudah ada di `.gitignore`).
- `SCAN_BACKEND` wajib `clamd` (atau `clamscan`) di produksi; `dev-noop` ditolak.
- `PRIVATE_STORAGE_ROOT` sengaja di luar `htdocs` agar lampiran tidak bisa diakses langsung.
- Path harus memakai **Site User yang benar** (contoh: `simpan-surat`).

---

## 7. Jalankan skrip instalasi

Masih di sesi **SITE USER** 🟦:

```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
bash deploy/cloudpanel/install.sh
```

Skrip (aman diulang) akan: membuat `venv/`, memasang `requirements.txt`, memuat `.env` dengan
**settings produksi** (`config.settings.prod`), membuat folder penyimpanan, `migrate`,
`collectstatic` (termasuk manifest WhiteNoise), `createcachetable`, `check`, dan membuat admin
bila `ADMIN_*` diisi.

Tanda berhasil: muncul `Instalasi selesai.` tanpa `Traceback`.

> **Jangan jalankan dengan `sudo`.** Jika pernah terlanjur dijalankan sebagai root, perbaiki:
> `sudo chown -R simpan-surat:simpan-surat /home/simpan-surat/htdocs/arsip.stkiphermon.web.id /home/simpan-surat/data`

---

## 8. Buat akun Administrator pertama

Jika `ADMIN_*` diisi di `.env`, akun admin sudah dibuat oleh `install.sh` — lewati ke Tahap 9.

Jika tidak, di sesi **SITE USER** 🟦:

```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py buat_admin \
  --username admin \
  --email admin@stkiphermon.web.id \
  --password 'SandiKuatAnda123' \
  --nama "Administrator"
```

Setelah berhasil login, sebaiknya beri tanda `#` pada `ADMIN_PASSWORD` di `.env` agar sandi
tidak tersimpan permanen di file.

---

## 9. Pasang layanan systemd (Gunicorn + worker)

Di sesi **ROOT** 🟥:

```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
bash deploy/cloudpanel/setup-systemd.sh simpan-surat arsip.stkiphermon.web.id 8000
```

Argumen: `<site_user> <domain> <app_port>`. Skrip kini **memeriksa pemilik `.env`** — jika
bukan Site User yang diminta, skrip berhenti dan menampilkan perintah `chown` yang benar
(mencegah error `PermissionError: .../.env`).

Cek status (keduanya harus `active (running)`):

```bash
systemctl status simpan-surat simpan-surat-worker --no-pager
journalctl -u simpan-surat -u simpan-surat-worker -f   # Ctrl+C untuk keluar
```

Uji lokal di server:

```bash
curl -s -H "Host: arsip.stkiphermon.web.id" http://127.0.0.1:8000/healthz/
```

Hasil diharapkan: `{"status": "ok", "db": "ok", ...}`.

**Jika muncul `PermissionError: .../.env`** (penyebab: Site User di systemd salah / file milik root):

```bash
chown -R simpan-surat:simpan-surat /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
chmod 600 /home/simpan-surat/htdocs/arsip.stkiphermon.web.id/.env
mkdir -p /home/simpan-surat/data/simpan-surat/private /home/simpan-surat/data/simpan-surat/branding
chown -R simpan-surat:simpan-surat /home/simpan-surat/data
# pastikan path di .env memakai /home/simpan-surat
sed -i 's|/home/[a-z-]*/data/simpan-surat|/home/simpan-surat/data/simpan-surat|g' /home/simpan-surat/htdocs/arsip.stkiphermon.web.id/.env
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
bash deploy/cloudpanel/setup-systemd.sh simpan-surat arsip.stkiphermon.web.id 8000
systemctl restart simpan-surat simpan-surat-worker
```

---

## 10. Aktifkan Cloudflare Tunnel (HTTPS otomatis)

Bagian ini **menggantikan** Langkah SSL Let's Encrypt di CloudPanel. Server lokal
(`192.168.1.100`) tidak perlu IP publik maupun port forwarding.

### 10a. Pasang `cloudflared` di server (sesi ROOT 🟥)

```bash
mkdir -p /usr/share/keyrings
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' > /etc/apt/sources.list.d/cloudflared.list
apt update
apt install -y cloudflared
cloudflared --version
```

### 10b. Buat tunnel di dashboard Cloudflare

1. Cloudflare dashboard → **Zero Trust** (sidebar kiri bawah) → pilih plan **Free** bila diminta.
2. **Networks → Tunnels → Create a tunnel**.
3. Pilih **Cloudflared** → **Next** → nama tunnel: `arsip-stkiphermon` → **Save tunnel**.
4. Pilih environment **Debian / Ubuntu (64-bit)** → Cloudflare menampilkan perintah:
   ```
   sudo cloudflared service install eyJhIjoi...<TOKEN>...
   ```
   Salin perintah itu (token rahasia — jangan dibagikan).

### 10c. Jalankan token di server (sesi ROOT 🟥)

```bash
sudo cloudflared service install eyJhIjoi...<TOKEN-ANDA>...
systemctl status cloudflared --no-pager
```

Harus `active (running)`; di dashboard tunnel berubah **HEALTHY**.

### 10d. Tambahkan subdomain `arsip` (Public Hostname)

Masih di halaman tunnel → tab **Public Hostname** → **Add a public hostname**:

| Kolom | Isi |
|---|---|
| Subdomain | `arsip` |
| Domain | `stkiphermon.web.id` |
| Path | (kosongkan) |
| Service → Type | `HTTP` |
| URL | `127.0.0.1:8000` |

Klik **Save hostname**. Cloudflare otomatis membuat record:
`CNAME arsip → <ID-TUNNEL>.cfargotunnel.com` (Proxied/oranye). Itulah yang menjadi
`arsip.stkiphermon.web.id`.

### 10e. SSL/TLS Cloudflare

1. Dashboard Cloudflare → domain `stkiphermon.web.id` → **SSL/TLS → Overview** →
   **Full (strict)** (jika muncul error 526, coba **Full**).
2. **SSL/TLS → Edge Certificates** → **Always Use HTTPS = ON**.

Uji dari PowerShell komputer Anda:

```powershell
nslookup arsip.stkiphermon.web.id
curl.exe -s https://arsip.stkiphermon.web.id/healthz/
```

Hasil: `{"status": "ok", "db": "ok", ...}`. Buka `https://arsip.stkiphermon.web.id` → login.

**Catatan:**
- Aplikasi sudah siap untuk tunnel: `ALLOWED_HOSTS` & `CSRF_TRUSTED_ORIGINS` memakai domain,
  `gunicorn.conf.py` mempercayai header proxy dari `127.0.0.1`.
- Cloudflare Free membatasi **upload per request 100 MB**; aplikasi mengunggah per potongan
  4–8 MB sehingga unggahan besar (hingga 1 GB) tetap aman.
- Vhost Nginx CloudPanel (termasuk `client_max_body_size 20m;`) tidak dipakai tunnel; tidak
  perlu diubah kecuali nanti beralih ke IP publik/Lampiran C.

### 10f. Akses tambahan lewat IP lokal `http://192.168.1.100` (LAN)

Agar aplikasi juga bisa dibuka dari komputer lain di jaringan LAN memakai IP privat server
(`192.168.1.100`) tanpa Cloudflare. **Hanya untuk jaringan internal** — HTTP polos tidak
terenkripsi; akses internet tetap `https://arsip.stkiphermon.web.id`.

Alur: `PC LAN → http://192.168.1.100 (Nginx port 80) → 127.0.0.1:8000 (Gunicorn) → Django`.
**Jangan akses `:8000` langsung dari PC** — Gunicorn sengaja hanya mendengarkan di
`127.0.0.1`; akses LAN harus lewat Nginx port 80.

Kerjakan berurutan dan cek hasil tiap tahap:

**1) Pastikan IP server & jaringan LAN benar**

Di server (ROOT 🟥):
```bash
ip -4 addr show | grep -w inet
```
Harus terlihat `192.168.1.100/24` pada interface LAN (mis. `eth0`/`ens18`). Jika IP server
berbeda, ganti semua `192.168.1.100` di langkah ini dengan IP yang benar.

Di PC (PowerShell):
```powershell
ipconfig | findstr /i "IPv4 Subnet"
ping -n 4 192.168.1.100
```
PC harus satu subnet (`192.168.1.x`, mask `255.255.255.0`) dan `ping` harus balasan
`Reply from 192.168.1.100`. Jika `Request timed out`:
- PC dan server beda jaringan/WiFi tamu/VLAN → pindahkan PC ke jaringan LAN yang sama.
- Ada isolasi klien (AP isolation) di WiFi → pakai kabel LAN atau matikan fitur itu.
- Server berupa VM (Proxmox/VirtualBox/VMware) mode NAT → ubah network adapter ke **Bridged**.
- Matikan VPN/proxy di PC yang mengalihkan trafik `192.168.x.x`.

**2) Pastikan Nginx jalan & mendengarkan port 80**

Di server (ROOT 🟥):
```bash
systemctl status nginx --no-pager
ss -tulpn | grep ':80 '
```
Harus ada baris `LISTEN ... 0.0.0.0:80 ... nginx`. Jika belum:
```bash
nginx -t && systemctl restart nginx
```

**3) Buat vhost khusus IP (paling andal — tidak dicampur dengan vhost CloudPanel)**

Di server (ROOT 🟥), salin-tempel satu blok ini:
```bash
cat > /etc/nginx/sites-enabled/ip-lan.conf <<'EOF'
server {
    listen 80;
    server_name 192.168.1.100;
    client_max_body_size 20m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
        proxy_read_timeout 120s;
    }
}
EOF
nginx -t && systemctl reload nginx
nginx -T 2>/dev/null | grep -n -A5 'server_name 192.168.1.100'
```
Perintah terakhir harus menampilkan blok `ip-lan.conf` di atas.

> Jika sebelumnya Anda sudah mengedit vhost CloudPanel, tidak masalah — biarkan; vhost
> `ip-lan.conf` yang cocok dengan `Host: 192.168.1.100` akan dipakai. Jangan mengubah nama
> berkas menjadi selain akhiran `.conf`.

**4) Buka firewall server untuk port 80**

Di server (ROOT 🟥):
```bash
ufw status verbose
```
Jika `Status: active` dan `80/tcp` belum `ALLOW`:
```bash
ufw allow 80/tcp
ufw allow 443/tcp
```
Jika memakai firewall lain/cloud (iptables, security group VPS), pastikan port 80 TCP diizinkan.

**5) Atur `.env` aplikasi**

Di sesi SITE USER 🟦:
```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
git pull
grep -n "DJANGO_SECURE_COOKIES" config/settings/prod.py
nano .env
```
Pastikan `.env` berisi tiga baris ini (gabungkan dengan nilai lama, pisahkan koma tanpa spasi):
```dotenv
DJANGO_ALLOWED_HOSTS=arsip.stkiphermon.web.id,192.168.1.100
DJANGO_CSRF_TRUSTED_ORIGINS=https://arsip.stkiphermon.web.id,http://192.168.1.100
DJANGO_SECURE_COOKIES=0
```
> `grep` tadi harus menampilkan baris `_secure_cookies = env_bool("DJANGO_SECURE_COOKIES", True)`.
> Jika tidak muncul, kode belum terbaru (jalankan `git pull`).
> `DJANGO_SECURE_COOKIES=0` membuat cookie login bisa dipakai lewat HTTP LAN.

**6) Restart aplikasi**

Di server (ROOT 🟥):
```bash
systemctl restart simpan-surat simpan-surat-worker
systemctl is-active simpan-surat simpan-surat-worker
```

**7) Uji berurutan (dari server dulu, lalu dari PC)**

Di server (ROOT 🟥):
```bash
curl -s -o /dev/null -w "via 127.0.0.1 -> HTTP %{http_code}\n" -H "Host: 192.168.1.100" http://127.0.0.1/healthz/
curl -s -i -H "Host: 192.168.1.100" http://127.0.0.1:8000/healthz/
```
- Jika `HTTP 200` dan JSON `{"status": "ok", ...}` → server siap.
- Jika `400` → `.env` (`ALLOWED_HOSTS`) belum benar / belum restart.
- Jika `502` → Gunicorn mati: `systemctl status simpan-surat`, `journalctl -u simpan-surat -n 30 --no-pager`.
- Jika `curl http://127.0.0.1:8000/...` gagal → masalah aplikasi/systemd dulu, bukan LAN.

Dari PC (PowerShell):
```powershell
Test-NetConnection 192.168.1.100 -Port 80
curl.exe -i http://192.168.1.100/healthz/
```
Harus `TcpTestSucceeded : True` dan HTTP 200. Lalu buka `http://192.168.1.100` di browser
(ketik lengkap dengan `http://`, jangan biarkan browser menambahkan `https://`; bila perlu
pakai mode Incognito). Login dan uji unggah lampiran kecil.

**8) Jika dari PC masih `ERR_CONNECTION_TIMED_OUT`**

Artinya paket dari PC tidak sampai ke port 80 server. Cek:
```powershell
ping -n 4 192.168.1.100
Test-NetConnection 192.168.1.100 -Port 80
tracert -d -h 5 192.168.1.100
```
- `ping` gagal juga → murni jaringan (subnet beda / AP isolation / VM NAT / VPN).
- `ping` OK tapi port 80 timeout → firewall server (`ufw status verbose`) atau firewall router
  yang memblokir trafik LAN antarklien.
- Coba juga dari perangkat lain (HP di WiFi/LAN yang sama) ke `http://192.168.1.100`.
- Coba `arp -a 192.168.1.100` di PC — pastikan MAC yang muncul adalah server (bukan perangkat lain dengan IP bentrok).

---

## 11. Pasang ClamAV (pemindai antivirus)

Lampiran **wajib** dipindai. Selama ClamAV belum tersedia, lampiran berstatus **Karantina**.

### 11a. Di sesi ROOT 🟥

```bash
sudo apt install -y clamav clamav-daemon
sudo systemctl stop clamav-freshclam || true
sudo freshclam
sudo systemctl start clamav-freshclam

sudo sed -i 's/^#\?TCPSocket .*/TCPSocket 3310/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?TCPAddr .*/TCPAddr 127.0.0.1/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?MaxFileSize .*/MaxFileSize 1100M/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?MaxScanSize .*/MaxScanSize 1100M/' /etc/clamav/clamd.conf
sudo sed -i 's/^#\?StreamMaxLength .*/StreamMaxLength 1100M/' /etc/clamav/clamd.conf
sudo systemctl restart clamav-daemon
sudo systemctl enable clamav-daemon clamav-freshclam
```

> `freshclam` pertama bisa beberapa menit mengunduh definisi virus. Jika gagal karena kunci
> lama, jalankan `sudo freshclam` sekali lagi.

### 11b. Verifikasi

```bash
sudo systemctl status clamav-daemon --no-pager
clamdscan --ping 1        # harus menjawab: PONG
```

Di aplikasi: login Administrator → **Pengaturan & Branding** → **Status Pemindai: Tersedia**.
Worker `simpan-surat-worker` otomatis memproses antrean karantina.

---

## 12. Aktifkan login Google (opsional)

1. Buka [Google Cloud Console](https://console.cloud.google.com/) → buat/pilih project.
2. **APIs & Services → OAuth consent screen**:
   - **External** (atau **Internal** bila Google Workspace kampus).
   - Nama aplikasi: `Simpan Surat Digital`, isi email dukungan.
   - Scope: `email`, `profile`, `openid`.
   - Jika status *Testing*, tambahkan akun kampus sebagai **test users**.
3. **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Web application**
   - Name: `Simpan Surat Digital`
   - **Authorized redirect URIs** (persis):
     `https://arsip.stkiphermon.web.id/auth/google/callback/`
4. Salin Client ID & Client secret ke `.env` (sesi SITE USER 🟦):

   ```bash
   cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
   nano .env
   ```
   ```dotenv
   GOOGLE_CLIENT_ID=xxxxxxxx.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxx
   ```
5. Restart layanan (sesi ROOT 🟥):
   ```bash
   sudo systemctl restart simpan-surat simpan-surat-worker
   ```
6. Di aplikasi: Administrator → **Pengaturan & Branding → Masuk dengan Google** → centang
   **Aktifkan tombol "Masuk dengan Google"** → **Simpan Pengaturan Google**.
7. Uji: logout → halaman login menampilkan tombol **Masuk dengan Google**. Hanya email yang
   terdaftar & aktif yang bisa masuk (tanpa registrasi otomatis).

---

## 13. Backup otomatis mingguan

1. Siapkan folder tujuan backup **di luar server** (disk eksternal / NFS / SMB), mis.
   `/mnt/backup-kampus/simpan-surat`, dan pastikan bisa ditulis user `simpan-surat`:
   ```bash
   sudo mkdir -p /mnt/backup-kampus/simpan-surat
   sudo chown simpan-surat:simpan-surat /mnt/backup-kampus/simpan-surat
   ```
2. Di sesi **SITE USER** 🟦:
   ```bash
   cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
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
3. Uji manual:
   ```bash
   bash deploy/cloudpanel/backup.sh
   ```
   Harus muncul `Backup selesai.` dan folder `simpan-surat-YYYYMMDD-HHMMSS` berisi
   `database.sql.gz` + `penyimpanan.tar.gz` (atau `.gpg`).
4. Tambah cron (sesi SITE USER 🟦): `crontab -e` → tambah di bawah:
   ```cron
   0 2 * * 0 cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id && /bin/bash deploy/cloudpanel/backup.sh >> /home/simpan-surat/logs/backup.log 2>&1
   15 1 * * * cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id && DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py bersihkan_unggahan >> /home/simpan-surat/logs/bersihkan.log 2>&1
   ```
   Cek: `crontab -l`. Panduan restore ada di `docs/OPERATIONS.md`.

---

## 14. Cek akhir: daftar verifikasi

- [ ] `https://arsip.stkiphermon.web.id/healthz/` → `{"status": "ok", "db": "ok", ...}`
- [ ] Halaman login tampil rapi (CSS/logo/font benar)
- [ ] Login Administrator berhasil
- [ ] Bisa menambah Pengguna, Kategori, dan Surat baru
- [ ] Unggah lampiran kecil (< 5 MB) → status menjadi **Bersih**
- [ ] Unduh & pratinjau lampiran berhasil
- [ ] **Pengaturan & Branding** menampilkan **Status Pemindai: Tersedia**
- [ ] `systemctl status simpan-surat simpan-surat-worker cloudflared` → ketiganya `active (running)`
- [ ] Reboot server (`sudo reboot`) → setelah hidup kembali, aplikasi tetap normal
- [ ] Backup manual berhasil dan berkas ada di `BACKUP_DIR`
- [ ] Browser menampilkan ikon gembok HTTPS (sertifikat Cloudflare)

---

## 15. Cara memperbarui aplikasi

Sesi **SITE USER** 🟦:
```bash
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id
git pull
bash deploy/cloudpanel/install.sh
```
Sesi **ROOT** 🟥:
```bash
sudo systemctl restart simpan-surat simpan-surat-worker
```
Lalu cek `/healthz/` dan login. Backup dulu sebelum update besar: `bash deploy/cloudpanel/backup.sh`.

---

## 16. Troubleshooting

| Gejala | Penyebab & solusi |
|---|---|
| `PermissionError: .../.env` di journalctl | Unit systemd memakai Site User salah atau `.env` milik root. Jalankan `setup-systemd.sh` dengan `simpan-surat`, lalu `chown -R simpan-surat:simpan-surat` folder aplikasi & `chmod 600 .env`. Lihat Tahap 9. |
| Cloudflare domain **Pending nameserver update** | Nameserver di registrar belum diganti ke NS Cloudflare. Cek `nslookup -type=NS stkiphermon.web.id 1.1.1.1`. |
| **502 Bad Gateway** di browser / Cloudflare | Gunicorn mati/port beda. `systemctl status simpan-surat`; `journalctl -u simpan-surat -n 50 --no-pager`; cocokkan `APP_PORT` dengan App Port CloudPanel & argumen `setup-systemd.sh`. |
| **DNS_PROBE_FINISHED_NXDOMAIN** / **Error 1033** | Public hostname `arsip` belum dibuat (Tahap 10d) atau layanan `cloudflared` mati. `systemctl status cloudflared`; cek dashboard tunnel **HEALTHY**. |
| Saat `cloudflared service install`: *service is already installed at /etc/systemd/system/cloudflared.service* | Sudah ada layanan cloudflared lama. Pakai tunnel lama di dashboard (tambah Public Hostname), atau hapus dulu: `cloudflared service uninstall` (atau `systemctl disable --now cloudflared && rm -f /etc/systemd/system/cloudflared.service && systemctl daemon-reload`), lalu jalankan ulang perintah `cloudflared service install <TOKEN>`. |
| **400 Bad Request / DisallowedHost** | `DJANGO_ALLOWED_HOSTS` belum `arsip.stkiphermon.web.id`. Perbaiki `.env`, lalu `sudo systemctl restart simpan-surat`. |
| **403 Forbidden (CSRF verification failed)** | `DJANGO_CSRF_TRUSTED_ORIGINS` harus `https://arsip.stkiphermon.web.id` (dengan `https://`, tanpa `/` di akhir). Restart layanan. |
| **500 Internal Server Error** — log menyebut `Missing staticfiles manifest` / `staticfiles.json` | Pastikan `.env` berisi `DJANGO_SETTINGS_MODULE=config.settings.prod`, lalu jalankan ulang `bash deploy/cloudpanel/install.sh` dan restart. |
| **CSS/JS tidak termuat** | Jalankan ulang `bash deploy/cloudpanel/install.sh` (`collectstatic`), hard-refresh browser `Ctrl+F5`. |
| **Error 526 / 521 / 522** dari Cloudflare | SSL/TLS mode belum **Full (strict)** (coba **Full**), atau tunnel tidak HEALTHY, atau Gunicorn mati. |
| **413 Request Entity Too Large** | Hanya terjadi bila lewat Nginx langsung (Lampiran C): tambahkan `client_max_body_size 20m;` di Vhost CloudPanel. Lewat tunnel: batas Cloudflare Free 100 MB per request (unggahan aplikasi per potongan jadi aman). |
| **Access denied for user** MySQL | `DB_NAME`/`DB_USER`/`DB_PASSWORD` di `.env` salah, atau DB belum dibuat. `DB_HOST=127.0.0.1`, `DB_PORT=3306`. |
| `DJANGO_SECRET_KEY produksi wajib` | Secret masih placeholder / < 32 karakter. Buat baru dengan `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| `SCAN_BACKEND=dev-noop ...` | Ganti `SCAN_BACKEND=clamd` di `.env`. |
| `pip install mysqlclient` gagal | Paket sistem belum terpasang — jalankan perintah apt Tahap 4b, ulangi `install.sh`. |
| `install.sh` gagal `Permission denied` | Dijalankan sebagai root, atau folder milik root. Jalankan sebagai `simpan-surat`; perbaiki `chown -R simpan-surat:simpan-surat ...`. |
| `git clone`: *destination path '.' already exists and is not empty* | Pakai cara `app-tmp` di Tahap 5. |
| Lampiran lama **Karantina** | ClamAV mati/tidak terhubung atau worker mati. `systemctl status clamav-daemon simpan-surat-worker`; `clamdscan --ping 1`; cek halaman Pengaturan → Status Pemindai. |
| Lampiran ditolak "Tidak dapat diperiksa lengkap" | Melebihi batas ClamAV / arsip rusak. Pastikan `MaxFileSize`/`MaxScanSize`/`StreamMaxLength` 1100M lalu restart `clamav-daemon`. |
| **Redirect URI mismatch** saat login Google | Daftarkan persis `https://arsip.stkiphermon.web.id/auth/google/callback/` di Google Cloud Console. |
| Email/website lain mati setelah pindah NS | Record MX/TXT/A lama belum disalin ke Cloudflare (Tahap 1a–1b). Salin ulang dari catatan; MX/TXT = DNS only. |
| Perubahan `.env` tidak berpengaruh | Restart layanan: `sudo systemctl restart simpan-surat simpan-surat-worker`. |
| Akses `http://192.168.1.100` menampilkan halaman default Nginx / 404 | Nama IP belum ditambahkan ke `server_name` vhost port 80 (Tahap 10f). Atau pakai berkas terpisah `/etc/nginx/sites-enabled/ip-lan.conf` lalu `nginx -t && systemctl reload nginx`. |
| `http://192.168.1.100` → 400 DisallowedHost / login gagal (CSRF/cookie) | Tambahkan `192.168.1.100` ke `DJANGO_ALLOWED_HOSTS` dan `http://192.168.1.100` ke `DJANGO_CSRF_TRUSTED_ORIGINS`, set `DJANGO_SECURE_COOKIES=0`, lalu restart layanan. |
| CloudPanel Let's Encrypt gagal | Wajar — server lokal tanpa IP publik. Tidak perlu: gunakan Cloudflare Tunnel (Tahap 10). |

**Diagnosis cepat (sesi ROOT 🟥):**

```bash
systemctl status simpan-surat simpan-surat-worker cloudflared --no-pager
journalctl -u simpan-surat -n 100 --no-pager
journalctl -u simpan-surat-worker -n 100 --no-pager
journalctl -u cloudflared -n 50 --no-pager
curl -s -H "Host: arsip.stkiphermon.web.id" http://127.0.0.1:8000/healthz/
```

---

## Lampiran A — Daftar perintah & alamat penting

```bash
# == SITE USER (simpan-surat) ==
cd /home/simpan-surat/htdocs/arsip.stkiphermon.web.id   # folder aplikasi
bash deploy/cloudpanel/install.sh                            # install/update aplikasi
bash deploy/cloudpanel/backup.sh                             # backup manual
nano .env                                                    # edit konfigurasi
crontab -l                                                   # lihat jadwal cron

# Buat admin manual (settings produksi)
DJANGO_SETTINGS_MODULE=config.settings.prod ./venv/bin/python manage.py buat_admin \
  --username admin --email admin@stkiphermon.web.id --password 'SandiKuatAnda123' --nama "Administrator"

# == ROOT (sudo) ==
bash /home/simpan-surat/htdocs/arsip.stkiphermon.web.id/deploy/cloudpanel/setup-systemd.sh \
  simpan-surat arsip.stkiphermon.web.id 8000
sudo systemctl restart simpan-surat simpan-surat-worker          # restart aplikasi
sudo systemctl status simpan-surat simpan-surat-worker cloudflared --no-pager
journalctl -u simpan-surat -f                                    # log aplikasi
journalctl -u cloudflared -f                                     # log tunnel
clamdscan --ping 1                                               # cek ClamAV
```

| Hal | Nilai |
|---|---|
| URL aplikasi | `https://arsip.stkiphermon.web.id` |
| Akses LAN (opsional) | `http://192.168.1.100` (butuh `DJANGO_SECURE_COOKIES=0`, lihat Tahap 10f) |
| Health check | `https://arsip.stkiphermon.web.id/healthz/` |
| Folder aplikasi | `/home/simpan-surat/htdocs/arsip.stkiphermon.web.id` |
| Penyimpanan lampiran | `/home/simpan-surat/data/simpan-surat/private` |
| Branding (logo) | `/home/simpan-surat/data/simpan-surat/branding` |
| File konfigurasi | `/home/simpan-surat/htdocs/arsip.stkiphermon.web.id/.env` |
| Layanan | `simpan-surat` (web), `simpan-surat-worker` (pemindai), `cloudflared` (tunnel) |
| Port aplikasi internal | `127.0.0.1:8000` |
| Redirect URI Google | `https://arsip.stkiphermon.web.id/auth/google/callback/` |
| Tunnel | dashboard Cloudflare → Zero Trust → Networks → Tunnels → `arsip-stkiphermon` |

---

## Lampiran B — Pindah domain dari instalasi lama

Jika aplikasi sudah berjalan di domain lama `arsip.stkiphermontimika.ac.id` dengan Site User
**`stkiphermontimika-arsip`** (folder `/home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id`),
ada 2 pilihan:

### Opsi B1 — Domain baru menunjuk ke instalasi lama (paling cepat, tanpa instal ulang)

Cara: tambahkan hostname baru di Cloudflare Tunnel yang sama ke port aplikasi yang sudah jalan
(`127.0.0.1:8000`). Aplikasi, database, dan penyimpanan lama tetap dipakai.

1. **Di Cloudflare Tunnel** (Zero Trust → Networks → Tunnels → pilih tunnel yang aktif):
   tambah **Public Hostname**:
   - Subdomain `arsip`, Domain `stkiphermon.web.id`, Service HTTP `127.0.0.1:8000`
   - Pastikan domain `stkiphermon.web.id` sudah Active di Cloudflare (Tahap 1) — record
     `CNAME arsip` dibuat otomatis.
2. **Di server, update `.env`** (sesi SITE USER 🟦 untuk instalasi lama):

   ```bash
   cd /home/stkiphermontimika-arsip/htdocs/arsip.stkiphermontimika.ac.id
   nano .env
   ```

   Ubah:
   ```dotenv
   DJANGO_ALLOWED_HOSTS=arsip.stkiphermon.web.id
   DJANGO_CSRF_TRUSTED_ORIGINS=https://arsip.stkiphermon.web.id
   ```
   (Tambahkan juga domain lama dipisah koma bila masih ingin keduanya bisa diakses:
   `DJANGO_ALLOWED_HOSTS=arsip.stkiphermon.web.id,arsip.stkiphermontimika.ac.id` dan
   `DJANGO_CSRF_TRUSTED_ORIGINS=https://arsip.stkiphermon.web.id,https://arsip.stkiphermontimika.ac.id`.)

3. **Restart layanan** (sesi ROOT 🟥):

   ```bash
   systemctl restart simpan-surat simpan-surat-worker
   ```

4. **Google OAuth (jika dipakai):** tambahkan redirect URI baru
   `https://arsip.stkiphermon.web.id/auth/google/callback/` di Google Cloud Console, lalu di
   aplikasi **Pengaturan & Branding → Masuk dengan Google** simpan ulang.

5. Uji `https://arsip.stkiphermon.web.id/healthz/` dan login.

> Catatan: folder & Site User lama (`stkiphermontimika-arsip`) tetap. Tidak perlu mengubah
> systemd/vhost. Jika nanti menghapus situs lama di CloudPanel, pastikan layanan systemd
> (`APP_DIR`) tidak ikut terhapus.

### Opsi B2 — Instalasi baru untuk domain baru + pindahkan data lama

Cocok bila ingin CloudPanel memiliki situs terpisah untuk domain baru.

1. Ikuti Tahap 2–10 dengan Site User baru (mis. `simpan-surat`) dan database baru
   (mis. `simpan_surat` — jika nama sama sudah dipakai, gunakan `simpan_surat_new`).
2. **Pindahkan database lama ke database baru** (di sesi ROOT/terminal):

   ```bash
   # dump DB lama
   mysqldump -u <DB_USER_LAMA> -p'<DB_PASS_LAMA>' <DB_NAME_LAMA> > /tmp/simpan_surat.sql
   # import ke DB baru
   mysql -u <DB_USER_BARU> -p'<DB_PASS_BARU>' <DB_NAME_BARU> < /tmp/simpan_surat.sql
   rm -f /tmp/simpan_surat.sql
   ```

   Lalu sesuaikan `DB_NAME`/`DB_USER`/`DB_PASSWORD` di `.env` baru dan jalankan
   `bash deploy/cloudpanel/install.sh` sebagai site user baru.
3. **Pindahkan lampiran & branding** (path di database bersifat relatif, jadi cukup salin folder):

   ```bash
   mkdir -p /home/simpan-surat/data/simpan-surat
   cp -a /home/stkiphermontimika-arsip/data/simpan-surat/private /home/simpan-surat/data/simpan-surat/
   cp -a /home/stkiphermontimika-arsip/data/simpan-surat/branding /home/simpan-surat/data/simpan-surat/
   chown -R simpan-surat:simpan-surat /home/simpan-surat/data
   ```

4. Aktifkan tunnel/Public Hostname untuk domain baru ke `127.0.0.1:8000` (port site baru; jika
   bentrok dengan site lama, ganti `APP_PORT` dan App Port CloudPanel site baru, mis. 8001).
5. Perbarui redirect URI Google dan backup path (Tahap 12–13).

---

## Lampiran C — Jika memakai IP publik + Let's Encrypt

Hanya bila router/server punya **IP publik** dan port 80/443 bisa dibuka (bukan CGNAT).
Cek di sesi ROOT: `curl -4 -s ifconfig.me` → bandingkan dengan WAN IP router.

1. Router: reservasi DHCP IP server (`192.168.1.100`), lalu port forwarding TCP 80 & 443
   → `192.168.1.100:80` dan `192.168.1.100:443`.
2. Cloudflare DNS → Records → tambah `A` `arsip` → `<IP publik router>`, Proxy status
   **DNS only (awan abu-abu)** untuk sementara.
3. Di server, ubah `DJANGO_ALLOWED_HOSTS`/`DJANGO_CSRF_TRUSTED_ORIGINS` tetap memakai domain
   (tidak berubah), lalu restart.
4. CloudPanel → **Sites → arsip.stkiphermon.web.id → SSL/TLS → Actions → New Let's Encrypt
   Certificate**.
5. Vhost CloudPanel: tambahkan `client_max_body_size 20m;` di dalam blok `server { }`.
6. Setelah sertifikat jadi, Anda boleh menyalakan proxy Cloudflare (oranye) dengan
   **Cloudflare Origin Certificate** (SSL/TLS → Origin Server → Create Certificate → salin ke
   CloudPanel SSL/TLS → Custom Certificate) dan SSL mode **Full (strict)**.
7. Untuk skenario ini, Langkah 10 (Cloudflare Tunnel) tidak dipakai. Uji
   `https://arsip.stkiphermon.web.id/healthz/`.

---

Panduan ringkas lainnya: `docs/DEPLOYMENT-CLOUDPANEL.md` dan `docs/OPERATIONS.md`.
