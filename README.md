# Simpan Surat Digital — STKIP Hermon Timika

Sistem informasi arsip surat digital (Django 5.2 LTS + MySQL/MariaDB, HTMX + Alpine.js + Tailwind CSS).

## Fitur

- Login username/email + **Masuk dengan Google** (opsional, hanya akun terdaftar & aktif).
- RBAC 4 peran: **Administrator**, **Petugas**, **Pimpinan**, **Pengguna biasa** — ditegakkan di server.
- Arsip surat: metadata, kategori, pencarian, filter, pagination, tampilan tabel (desktop) & kartu (mobile).
- Lampiran privat: unggah **chunked/streaming** (maks. 1 GB per surat), karantina + pemindaian **ClamAV**, penolakan arsip berpassword, pratinjau PDF/gambar aman.
- Soft delete + Kotak Sampah + pemulihan (Administrator).
- Dashboard statistik per peran dengan filter rentang tanggal, grafik tren bulanan, kategori, sumber penerimaan, surat terbaru.
- Log aktivitas append-only (read-only).
- Pengaturan & Branding: nama aplikasi, logo vertikal/horizontal, warna tema, toggle Google Sign-In, kesehatan sistem & penyimpanan.
- Paket deploy **CloudPanel** (Python Site + Gunicorn + systemd), skrip backup/restore, monitoring `/healthz/`.

## Teknologi

| Komponen | Versi |
|---|---|
| Python | 3.12+ (dev 3.13) |
| Django | 5.2 LTS |
| Database | MySQL 8 / MariaDB 10.11+ |
| Frontend | Template server-rendered, HTMX 2, Alpine.js 3, Tailwind CSS 3.4 (dikompilasi) |
| Server | Gunicorn + systemd di belakang Nginx CloudPanel |

## Menjalankan di Lokal (pengembangan)

```powershell
# 1) Database MySQL/MariaDB lokal (port 3307, lihat scripts/dev_db.ps1)
powershell -ExecutionPolicy Bypass -File scripts\dev_db.ps1 start

# 2) Virtualenv & dependensi
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 3) Migrasi & data demo (opsional, butuh DEBUG=1 di .env)
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo

# 4) Jalankan
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

Salin `.env.example` → `.env` lalu sesuaikan bila perlu. Login demo (`seed_demo`): `m.wenda@stkip-hermon.ac.id` / `Demo12345!`.

## Testing

```powershell
# Sekali saat pertama / setelah migrasi baru (membuat DB uji bisa beberapa menit):
.\.venv\Scripts\python.exe -m pytest --create-db -q
# Berikutnya (cepat):
.\.venv\Scripts\python.exe -m pytest --reuse-db -q
# Coverage:
.\.venv\Scripts\python.exe -m pytest --reuse-db --cov=apps --cov=config --cov-report=term-missing -q
```

Testing berjalan di **MySQL/MariaDB** (bukan SQLite).

## Struktur

```
config/            settings (base/dev/prod/test), urls, wsgi/asgi
apps/accounts/     User kustom, autentikasi, Google OAuth, manajemen pengguna
apps/arsip/        Kategori, Surat, Lampiran, staging unggahan, scan, dashboard, log
apps/core/         Pengaturan (branding), template tags, healthz, halaman galat
templates/         Template halaman & partial
static/            CSS hasil build, JS, vendor (htmx/alpine/lucide), font, logo
static_src/        Sumber Tailwind (input.css + tailwind.config.js)
deploy/cloudpanel/ Paket instalasi & operasional CloudPanel
docs/              Spesifikasi, rencana, panduan deployment & operasional
tests/             Testing pytest
```

## Build Ulang CSS

Setelah mengubah template/JS:

```powershell
npm install
npm run build:css
```

`static/css/app.css` hasil build ikut di-commit, sehingga server produksi tidak membutuhkan Node.js.

## Dokumentasi

- `docs/superpowers/specs/2026-12-20-simpan-surat-digital-design.md` — dokumen desain.
- `docs/superpowers/plans/2026-12-20-simpan-surat-digital.md` — rencana implementasi.
- `docs/DEPLOYMENT-CLOUDPANEL.md` — panduan instalasi di server CloudPanel (termasuk Google OAuth, ClamAV, backup).
- `docs/OPERATIONS.md` — operasional: backup/pemulihan, pemantauan, pemeliharaan.
