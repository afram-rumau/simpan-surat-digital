# Desain Aplikasi — Simpan Surat Digital (STKIP Hermon Timika)

Tanggal: 20 Desember 2026
Status: Draft untuk persetujuan

## 1. Intent dan Alasan

Membangun ulang **Simpan Surat Digital — STKIP Hermon Timika** sebagai aplikasi web
produksi sesuai PRD (`2026-12-20-simpan-surat-digital-design.md`) dan desain UI/UX
yang diunggah (11 layar `stitch_simpan_surat_digital_portal/*/code.html` + design
system), dengan **Python (Django) dan MySQL**. Aplikasi harus:

- terasa seperti aplikasi enterprise yang profesional (desain sesuai design system,
  responsif, cepat, aman, dapat diaudit);
- dapat dipasang **langsung di server lokal Ubuntu + CloudPanel** tanpa hambatan
  (satu Python site, Gunicorn di belakang Nginx CloudPanel, systemd, MySQL/MariaDB);
- menggantikan MFA dengan **login via Gmail (Google OAuth 2.0)** sebagai metode
  login tambahan.

## 2. Goals

- Metadata surat + lampiran privat (dokumen, gambar, ZIP, RAR), total maks. **1 GB per surat**.
- Unggah **streaming/chunked** (tidak memuat berkas besar ke RAM) dengan progres.
- Lampiran **dikarantina** sampai pemindaian antivirus (ClamAV) bersih; arsip
  berpassword ditolak otomatis; bila pemindai tidak tersedia, lampiran tetap
  terkarantina.
- RBAC 4 peran (Administrator, Petugas, Pimpinan, Pengguna biasa) di daftar,
  pencarian, dashboard, detail, pratinjau, unduhan, dan URL langsung lampiran.
- Dashboard dengan statistik terfilter rentang tanggal, grafik tren bulanan,
  distribusi kategori, sumber penerimaan, surat terbaru, pintasan log (Admin).
- Soft delete + Kotak Sampah + pemulihan (hanya Administrator).
- Log aktivitas append-only (hanya Administrator).
- Kategori, pengguna & peran, pengaturan & branding.
- Login username/email + kata sandi, dan **Masuk dengan Google** (hanya akun aktif
  yang sudah terdaftar; tanpa auto-registrasi).
- Paket deployment CloudPanel siap pakai + skrip backup mingguan + dokumentasi.
- Testing otomatis menyeluruh yang berjalan di MySQL.

## 3. Non-goals (versi pertama)

- MFA (dihapus atas permintaan).
- Integrasi otomatis email/WhatsApp; disposisi/persetujuan; OCR; ekstraksi ZIP/RAR.
- Aplikasi mobile native.
- Hapus permanen dari UI (hanya soft delete; kebijakan retensi belum ditetapkan).
- Frontend terpisah (React/Next.js). Dipilih HTMX + Alpine.js.

## 4. Anti-goals (gagal jika)

- Izin hanya dicek di UI, bukan di server.
- Berkas lampiran bisa diakses langsung lewat URL publik.
- Berkas besar dimuat utuh ke memori saat unggah/unduh.
- Lampiran berisiko lolos tanpa karantina.
- Instalasi CloudPanel butuh langkah manual yang rapuh atau CDN eksternal saat runtime.
- Log aktivitas bisa diubah/dihapus dari aplikasi.

## 5. Constraints dan Lingkungan

- **Target produksi:** server lokal Dell PowerEdge T40, Ubuntu + CloudPanel v2,
  Nginx (reverse proxy ke app port), MySQL 8 / MariaDB, Python 3.12 (CloudPanel
  Python site), systemd. RAM 8 GB, HDD 1 TB.
- **Pengembangan/uji lokal:** Windows, Python 3.13.7, Node 24 (hanya untuk build CSS
  Tailwind). Database uji memakai **MySQL 8 / MariaDB 10.11+ portabel** yang
  dijalankan lokal (Django 5.2 mensyaratkan MariaDB 10.5+ / MySQL 8.0.11+; XAMPP
  lokal MariaDB 10.4.24 tidak memenuhi syarat dan tidak diubah). Produksi memakai
  MySQL 8 / MariaDB 10.11+ bawaan CloudPanel.
- Aset desain: 11 layar HTML (Tailwind + Lucide + Google Fonts), design system MD,
  logo PNG vertikal (login) dan horizontal (sidebar) di `H:\with AI\`.
- Bahasa antarmuka: Indonesia. Zona waktu: WIT (`Asia/Jayapura`), `USE_TZ=True`.
- Tanpa CDN saat runtime: font, ikon, JS, CSS di-host sendiri agar tetap berjalan di
  jaringan lokal tanpa internet.

## 6. Pendekatan yang Dipertimbangkan

1. Django full-stack server-rendered + MySQL — sederhana, paling dekat PRD.
2. **Django + HTMX + Alpine.js + Tailwind + MySQL — DIPILIH.** Satu aplikasi Python;
   interaksi modern (live filter, drawer, modal, unggah bertahap + progres, toast)
   tanpa frontend terpisah; deploy satu Python site di CloudPanel.
3. Django REST API + Next.js 15 terpisah — ditolak: dua deployment, CORS/auth,
   pipeline build, lebih banyak titik gagal.

## 7. Arsitektur dan Struktur Proyek

Django 5.2 LTS, MySQL via `mysqlclient`, template server-rendered + HTMX 2 +
Alpine.js 3, Tailwind CSS 3.4 yang dikompilasi ke `static/css/app.css` (di-commit;
produksi tidak butuh Node), WhiteNoise untuk file statis, Gunicorn + systemd.

```
arsip digital stkiphermon/
├─ manage.py
├─ config/                 # settings (base/dev/prod via env), urls, wsgi, asgi
├─ apps/
│  ├─ accounts/            # User kustom, role, backend login, Google OAuth, manajemen pengguna
│  ├─ arsip/               # Kategori, Surat, Lampiran, UnggahanSementara, scan, dashboard, log, trash
│  └─ core/                # Pengaturan (branding), context processor, health, error pages, UI tags
├─ templates/              # base shell, login, dashboard, arsip, detail, form, trash, kategori,
│                          # pengguna, log, pengaturan, partials HTMX
├─ static/                 # css/app.css (hasil build), vendor/ (htmx, alpine, lucide), fonts/, img/
├─ static_src/             # input Tailwind + tailwind.config.js (sumber build)
├─ deploy/cloudpanel/      # install.sh, .env.example, gunicorn.conf.py, unit systemd,
│                          # backup.sh, cron, catatan vhost Nginx
├─ docs/                   # dokumen ini, panduan instalasi & operasional
└─ tests/ (per app)        # pytest + pytest-django
```

## 8. Model Data (MySQL, utf8mb4, InnoDB)

### 8.1 `accounts.User` (AbstractUser)
- `username` unik (150), `email` unik (254), `nama_lengkap` (150).
- `role`: `admin` | `petugas` | `pimpinan` | `pengguna` (default `pengguna`).
- `is_active` (bawaan) = Aktif/Nonaktif. `google_sub` (255, null, unik) untuk menautkan akun Google.
- `is_staff`/`is_superuser` tidak dipakai untuk otorisasi aplikasi; `/admin` Django tidak diekspos.
- Backend login kustom: identifier = `username` **atau** `email` (case-insensitive untuk email).

### 8.2 `arsip.Kategori`
- `nama` unik (100), `deskripsi` teks kosong, `created_at`, `updated_at`.

### 8.3 `arsip.Surat`
- `nomor_surat` (120, indeks), `perihal` (255, indeks), `pengirim` (200, indeks).
- `tanggal_surat` (date, indeks), `tanggal_diterima` (date, indeks).
- `kategori` FK `Kategori` (PROTECT, indeks).
- `sumber`: `email` | `whatsapp` | `scan` (label Email, WhatsApp, Scan/Dokumen; indeks).
- `tingkat_akses`: `umum` | `internal` | `sangat_rahasia` (indeks).
- `deskripsi` teks kosong; `lokasi_fisik` (255, kosong, indeks).
- `created_by` FK User (PROTECT), `updated_by` FK User (null, PROTECT), `created_at`, `updated_at`.
- Soft delete: `deleted_at` (null, indeks), `deleted_by` FK User (null, PROTECT).
- Manager: `Surat.objects` hanya aktif (`deleted_at IS NULL`); `Surat.all_objects` semua.
- Nomor surat diinput manual, teks bebas, **tidak** wajib unik.

### 8.4 `arsip.Lampiran`
- `surat` FK `Surat` (CASCADE, related `lampiran`).
- `nama_asli` (255, nama berkas asli yang sudah dibersihkan), `file` FileField ke
  **PrivateStorage** (folder acak `lampiran/<uuid>/<nama_aman>`), di luar web root.
- `ukuran` (bytes), `ekstensi` (16), `mime_type` (100), `sha256` (64).
- `status_scan`: `menunggu` | `memindai` | `bersih` | `ditolak`.
- `alasan_ditolak` (200, kosong): "Berpassword", "Terdeteksi virus: <nama>", dll.
- `scan_selesai_at` (null), `diunggah_oleh` FK User (PROTECT), `created_at`.
- Ekstensi yang diizinkan (whitelist): `pdf doc docx xls xlsx ppt pptx txt odt ods odp jpg jpeg png webp gif zip rar`.
- Konstanta `MAKS_TOTAL_PER_SURAT = 1 GiB (1.073.741.824 byte)` (dapat dioverride setting untuk uji).

### 8.5 `arsip.UnggahanSementara` (staging unggah bertahap)
- `id` UUID (token), `pengguna` FK, `nama_asli`, `ukuran_diklaim`, `ukuran_diterima`,
  `ekstensi`, `mime_type`, `file` (PrivateStorage folder `staging/`), `sha256`.
- `status`: `mengunggah` | `menunggu` | `memindai` | `bersih` | `ditolak`.
- `alasan_ditolak`, `dibuat_pada`, `kedaluwarsa_pada` (default +24 jam).
- Saat formulir surat disimpan, baris ini dikonversi menjadi `Lampiran` (berkas
  dipindah/dipakai bersama, status scan & alasan ikut). Staging yatim dihapus oleh
  perintah `bersihkan_unggahan`.

### 8.6 `arsip.ActivityLog` (append-only)
- `waktu` (auto_now_add, indeks), `user` FK (SET_NULL), `username_snapshot`,
  `nama_snapshot`, `peran_snapshot`, `jenis` (40, indeks), `objek_tipe` (40),
  `objek_id` (64), `objek_label` (255), `ringkasan` (500, tanpa isi surat/berkas/kata sandi),
  `ip_address` (null).
- Jenis minimal: `LOGIN_SUKSES`, `LOGIN_GAGAL`, `LOGIN_GOOGLE`, `LOGOUT`,
  `TAMBAH_SURAT`, `UBAH_SURAT`, `SOFT_DELETE`, `PULIHKAN_SURAT`, `UNGGAH_LAMPIRAN`,
  `HAPUS_LAMPIRAN`, `TOLAK_BERKAS`, `UNDUH_BERKAS`, `BUKA_RAHASIA`,
  `TAMBAH_KATEGORI`, `UBAH_KATEGORI`, `HAPUS_KATEGORI`, `TAMBAH_PENGGUNA`,
  `UBAH_PENGGUNA`, `RESET_SANDI`, `UBAH_BRANDING`, `UBAH_PENGATURAN`.
- Append-only di lapisan aplikasi: `save()` menolak update (hanya insert), `delete()`
  dan `QuerySet.update()/delete()` dilarang; tidak ada UI ubah/hapus.

### 8.7 `core.Pengaturan` (singleton, pk=1)
- `nama_aplikasi`, `logo_vertikal` (ImageField), `logo_horizontal` (ImageField),
  `warna_primary` (#0E2841), `warna_accent` (#FFD100), `warna_surface` (#FFFFFF),
  `google_login_aktif` (bool, default False), `updated_at`, `updated_by`.
- Default logo = PNG yang diunggah pengguna (disalin ke `static/img/branding/`);
  bila kosong, template memakai logo vektor bawaan.
- Kredensial Google (Client ID/Secret) hanya dari `.env`, tidak disimpan di DB.
- Helper `Pengaturan.load()` (cache per request/proses).

## 9. Matriks Izin (ditegakkan di server)

| Kemampuan | Admin | Petugas | Pimpinan | Pengguna |
|---|---|---|---|---|
| Lihat Umum | ✓ | ✓ | ✓ | ✓ |
| Lihat Internal | ✓ | ✓ | ✓ | ✗ |
| Lihat Sangat Rahasia | ✓ | ✗ | ✓ | ✗ |
| Dashboard internal | ✓ | ✓ (Umum+Internal) | ✓ (semua) | ✗ (diarahkan ke Arsip Umum) |
| Tambah surat | ✓ | ✓ (Umum/Internal saja) | ✗ | ✗ |
| Ubah surat / lampiran setelah simpan | ✓ | ✗ | ✗ | ✗ |
| Soft delete / Kotak Sampah / Pulihkan | ✓ | ✗ | ✗ | ✗ |
| Pratinjau & unduh lampiran | ✓ | sesuai surat yang boleh dilihat | sesuai surat yang boleh dilihat | hanya Umum |
| Kategori, Pengguna, Log, Pengaturan | ✓ | ✗ | ✗ | ✗ |

- Pelanggaran akses pada objek → **404** (tidak membocorkan keberadaan) atau 403
  untuk aksi yang jelas terlarang; tidak pernah mengembalikan data.
- `Pengguna biasa` yang membuka `/dashboard/` diarahkan ke `/surat/` (tampilan Arsip
  Surat Umum, desain `w_02`).
- Surat terhapus tidak muncul di daftar/pencarian/dashboard/URL langsung (404),
  kecuali di Kotak Sampah (Admin).
- Pembuatan surat `sangat_rahasia` hanya Admin (validasi form + server).
- Admin tidak bisa menonaktifkan/menurunkan perannya sendiri bila itu admin aktif
  terakhir; reset kata sandi menghasilkan sandi sementara yang ditampilkan sekali.

## 10. Alur Utama

### 10.1 Login
- `/masuk/` (desain `w_01`): identifier + kata sandi, tombol "Masuk dengan Google"
  (tampil bila `google_login_aktif` **dan** kredensial env tersedia).
- Sukses → log `LOGIN_SUKSES`, arahkan sesuai peran (`/` → redirect).
- Gagal → pesan generik, log `LOGIN_GAGAL`. Rate limit: maks. 5 kegagalan per
  (identifier+IP) dalam 15 menit → ditolak sementara (cache database).
- Logout via POST + CSRF, log `LOGOUT`.

### 10.2 Login Google (OAuth 2.0 Authorization Code + PKCE via Authlib)
- `/auth/google/` → redirect ke Google; `/auth/google/callback/` → tukar token,
  ambil `email`, `email_verified`, `sub`.
- Hanya `email_verified=True`; cari `User` aktif dengan email sama (case-insensitive).
  - Tidak ada / nonaktif → kembali ke login dengan pesan "Akun Google ini belum
    terdaftar atau nonaktif. Hubungi Administrator.", log `LOGIN_GAGAL`.
  - Ada → tautkan `google_sub` bila kosong (bila sudah terisi dan berbeda → tolak),
    login, log `LOGIN_GOOGLE`. Peran mengikuti akun (bukan dari Google).
- Dinonaktifkan → route mengembalikan 404/redirect dengan pesan.
- Redirect URI yang didaftarkan di Google Cloud Console:
  `https://<domain>/auth/google/callback/` (ditampilkan di halaman Pengaturan).

### 10.3 Unggah Lampiran Bertahap (chunked) + Karantina
1. Pengguna memilih berkas di formulir (Tambah/Ubah surat). Untuk tiap berkas:
   `POST /unggahan/mulai/` (nama, ukuran, tipe) → server memvalidasi ekstensi
   whitelist & sisa kuota (total lampiran surat + staging ≤ 1 GB) → token UUID.
2. Klien mengirim potongan berurutan (`POST /unggahan/<uuid>/potongan/`, body biner,
   ukuran potongan default 4 MB, dapat dikonfigurasi) dengan progres di UI. Server
   menulis append ke berkas staging secara streaming; menolak potongan yang melebihi
   ukuran diklaim/kuota; tidak pernah memuat seluruh berkas ke memori.
3. `POST /unggahan/<uuid>/selesai/` → server menghitung SHA-256 streaming, mendeteksi
   arsip berpassword (ZIP: flag bit enkripsi; RAR: header terenkripsi via `rarfile`).
   - Berpassword → status `ditolak` ("Berpassword"), berkas dihapus, log `TOLAK_BERKAS`.
   - Bersih dari enkripsi → status `menunggu` (karantina), masuk antrean pindai.
4. Pemindai (worker `scan_worker` / inline di dev) memproses `menunggu` → `memindai`:
   - ClamAV (`clamd` TCP INSTREAM; atau `clamscan` CLI) → bersih ⇒ `bersih`;
     terinfeksi ⇒ `ditolak`, berkas dihapus, log `TOLAK_BERKAS`.
   - **Galat permanen per-berkas** (berkas melebihi `MaxFileSize`/`MaxScanSize`
     ClamAV, arsip rusak/tidak bisa diperiksa lengkap, error parser) ⇒ `ditolak`
     dengan alasan ("Tidak dapat diperiksa lengkap"), berkas dihapus, log
     `TOLAK_BERKAS`. Polling berhenti.
   - **Pemindai tidak tersedia** (clamd mati/tidak terpasang/koneksi gagal) ⇒ tetap
     `menunggu` (karantina) dengan penjadwalan ulang eksponensial (maks. tiap 5
     menit); UI menghentikan polling cepat dan menampilkan "Menunggu pemindai —
     berkas dikarantina".
5. UI menampilkan status per berkas (Bersih / Memindai… / Karantina / Ditolak:
   Berpassword) dengan polling HTMX tiap 2 detik selama `menunggu|memindai`.
6. Saat formulir disimpan: validasi ulang total ≤ 1 GB; buat `Surat` + `Lampiran`
   dari staging; log `TAMBAH_SURAT` + `UNGGAH_LAMPIRAN`. Berkas `ditolak` tidak ikut.
7. Berkas yang sudah tersimpan hanya bisa diunduh/dipratinjau bila `status_scan =
   'bersih'`; selain itu ditolak (pesan "Berkas masih dikarantina").
8. Backend pemindai via env `SCAN_BACKEND`: `clamd` (default produksi), `clamscan`,
   `none`, dan `dev-noop` (**hanya** bila `DEBUG=True`; di produksi ditolak saat start).

### 10.4 Unduh & Pratinjau
- `/lampiran/<id>/unduh/` → cek login + izin surat + status bersih → FileResponse
  streaming `application/octet-stream` + `Content-Disposition: attachment`; log
  `UNDUH_BERKAS`.
- `/lampiran/<id>/pratinjau/` → hanya PDF dan gambar (jpg/jpeg/png/webp/gif) berstatus
  bersih; `Content-Disposition: inline`; mendukung header `Range` tunggal untuk PDF;
  log `BUKA_RAHASIA` bila surat Sangat Rahasia. Tipe lain menampilkan placeholder
  "Pratinjau tidak tersedia — unduh berkas".
- Detail surat Sangat Rahasia yang dibuka → log `BUKA_RAHASIA`.
- Semua respons lampiran memakai `X-Content-Type-Options: nosniff`.

### 10.5 Dashboard (`/dashboard/`)
- Hanya Admin, Petugas, Pimpinan (Pengguna → `/surat/`).
- Filter rentang tanggal `dari`–`sampai` (default 1 Jan tahun berjalan s.d. hari ini;
  berdasarkan `tanggal_diterima`), tombol Terapkan Filter & Reset.
- Semua statistik dihitung dari queryset yang sudah difilter izin peran.
- Konten: 4 KPI (Total Surat, Sumber Email, WhatsApp, Scan/Dokumen + persentase),
  Tren Arsip Bulanan (batang berpasangan: *Surat Masuk* = jumlah surat; *Terverifikasi*
  = surat dengan ≥1 lampiran dan semua lampirannya `bersih`), Jumlah per Kategori
  (bar distribusi, urut terbesar), Sumber Penerimaan (donut CSS + legenda persen),
  tabel Surat Terbaru (5 terbaru sesuai izin), kartu Log Aktivitas Terbaru (hanya
  Admin, 4 terbaru + tautan Buka Log Lengkap).
- Grafik memakai HTML/CSS/SVG server-rendered (tanpa pustaka chart/CDN).

### 10.6 Daftar Arsip (`/surat/`)
- Admin/Petugas/Pimpinan: tabel `w_04` (Nomor, Perihal, Pengirim, Tgl Diterima,
  Sumber, Akses, Lokasi Fisik, Berkas, Aksi) + kartu ringkas di mobile (`w_04m`).
- Pengguna biasa: tampilan `w_02` "Arsip Surat Umum" (kolom: Nomor, Perihal,
  Pengirim, Tanggal Surat, Kategori, Lokasi Fisik, Lampiran, Akses, Aksi).
- Filter: pencarian (nomor, perihal, pengirim, lokasi fisik), kategori, sumber,
  tingkat akses (hanya opsi yang boleh dilihat peran), rentang tanggal diterima;
  reset filter; pagination 10/25/50 (default 10), hitungan "1–10 dari N surat".
- Filter memakai query GET sehingga bisa di-bookmark/di-share; HTMX memperbarui
  bagian tabel saat filter berubah (dengan fallback form penuh tanpa JS).
- Tombol "Tambah Surat Baru" hanya Admin/Petugas.

### 10.7 Tambah / Ubah Surat (`/surat/tambah/`, `/surat/<id>/ubah/`)
- Form 3 bagian sesuai `w_05`: Metadata Dasar; Arsip Fisik & Catatan; Lampiran Digital.
- Validasi server: field wajib, tanggal masuk akal (tanggal_surat/diterima valid),
  tingkat akses yang diizinkan peran, total lampiran ≤ 1 GB, ekstensi whitelist.
- Tambah: Admin & Petugas. Ubah: hanya Admin; Admin dapat menambah lampiran baru dan
  menghapus lampiran yang ada (berkas dihapus, log `HAPUS_LAMPIRAN`). Petugas tidak
  bisa mengubah surat yang sudah tersimpan.
- Tombol "Simpan Surat & Lampiran" (sticky footer), "Batal".

### 10.8 Detail Surat (`/surat/<id>/`)
- Header: nomor + perihal, badge akses; tombol Edit & Hapus (Soft Delete) hanya Admin.
- Panel pratinjau (PDF/gambar inline via iframe/img; ZIP/RAR/berkas karantina →
  placeholder + tombol unduh), Metadata Surat, Informasi Audit (dicatat oleh + peran,
  waktu buat, terakhir diubah; format `DD MMM YYYY, HH:MM WIT`), Daftar Lampiran
  (status + tombol Unduh/Pratinjau).
- Soft delete via POST terkonfirmasi (modal) → redirect daftar + toast.

### 10.9 Kotak Sampah (`/sampah/`) — Admin
- Tabel surat terhapus (Nomor, Perihal, Tingkat Akses, Dihapus Oleh, Waktu Hapus,
  Aksi Pulihkan) + pagination; hitungan badge di sidebar.
- Pulihkan via POST → `deleted_at/deleted_by = NULL`, log `PULIHKAN_SURAT`.
- Tidak ada hapus permanen.

### 10.10 Kategori (`/kategori/`) — Admin
- Tabel (Nama, Total Surat, Deskripsi, Aksi) + pencarian; modal/tombol Tambah/Ubah
  (nama wajib unik, deskripsi); hapus hanya bila tidak dipakai surat (jika dipakai
  → pesan galat). Log `TAMBAH/UBAH/HAPUS_KATEGORI`.

### 10.11 Pengguna & Peran (`/pengguna/`) — Admin
- Tabel (Nama, Username/Email, Peran, Status, Login Terakhir, Aksi) + filter peran,
  status, pencarian.
- Tambah pengguna (nama, username, email, peran, kata sandi atau buat otomatis).
- Ubah pengguna (nama, email, peran, status). Reset kata sandi (tampilkan sandi
  sementara sekali). Aktifkan/Nonaktifkan. Proteksi admin terakhir. Log terkait.

### 10.12 Log Aktivitas (`/log/`) — Admin
- Tabel append-only (Timestamp, Pengguna, Peran, Jenis Aktivitas, Objek Target,
  Ringkasan Metadata) + filter jenis, pengguna, tanggal, pencarian; pagination
  25/50/100; read-only.

### 10.13 Pengaturan & Branding (`/pengaturan/`) — Admin
- Branding: nama aplikasi, unggah logo vertikal & horizontal (PNG/JPG/SVG? → PNG/JPG/WebP,
  maks. 2 MB, preview langsung), warna primary/accent/surface (color picker + hex;
  diterapkan sebagai CSS variable ke seluruh UI), tombol Simpan Branding.
- Login Google: toggle aktif/nonaktif + status kredensial env + Redirect URI.
- Kesehatan Sistem & Penyimpanan: pemakaian disk partisi penyimpanan privat
  (`shutil.disk_usage`), indikator status ClamAV, jumlah lampiran dalam karantina,
  info jadwal backup mingguan (read-only). Log `UBAH_BRANDING`/`UBAH_PENGATURAN`.

### 10.14 Kesehatan (`/healthz/`)
- JSON `{status:"ok", db:"ok", waktu:...}` untuk monitoring; tanpa data sensitif.

## 11. UI/UX dan Aset

- **Design system** diikuti persis: palet Deep Navy `#0E2841`, Hermon Gold `#FFD100`,
  putih, surface `#F5F7FA`, border `#E2E8F0`, warna semantik; font Plus Jakarta Sans
  (heading), Inter (body/tabel), JetBrains Mono (nomor surat/waktu); radius 8/12/16/pill;
  shadow navy lembut; motion 120ms/220ms dan menghormati `prefers-reduced-motion`.
- **Layout**: sidebar tetap 240px navy (band logo putih + border emas 3px), topbar
  sticky 64px (judul + badge peran + pencarian cepat + avatar inisial/nama), konten
  fluid `max-width 1280px`; di mobile (<1024px) sidebar menjadi drawer (Alpine) dengan
  overlay, topbar menampilkan tombol menu; tabel arsip berubah menjadi kartu.
- **Komponen**: badge akses (Umum hijau, Internal kuning, Sangat Rahasia merah), tombol
  primer/sekunder/ikon, kartu, input, tabel, modal, toast (dari `django.contrib.messages`,
  auto-dismiss), empty state dengan aksi pemulihan, pagination pill.
- **Kontras & aksesibilitas**: label/aria, fokus terlihat, tombol ikon berlabel,
  modal dapat ditutup Esc, urutan heading benar.
- **Aset mandiri**: CSS Tailwind hasil kompilasi, `htmx.min.js`, `alpine.min.js`,
  `lucide.min.js`, font woff2 — semuanya di `static/` (tanpa CDN).
- Ikon memakai Lucide; logo default memakai PNG unggahan pengguna untuk halaman login
  (vertikal) dan sidebar/topbar (horizontal).
- Halaman galat 403/404/500 bergaya konsisten.

## 12. Keamanan

- Otorisasi di server pada setiap view (dekorator/mixin peran + queryset terfilter).
- CSRF aktif; cookie sesi HttpOnly, `SameSite=Lax`, `Secure` di produksi; HSTS di
  Nginx CloudPanel (HTTPS); `X-Content-Type-Options`, `Referrer-Policy`,
  `X-Frame-Options: SAMEORIGIN` (pratinjau inline same-origin).
- Validasi unggah berlapis: whitelist ekstensi, batas ukuran, cek sidik magic
  (PDF `%PDF`, ZIP `PK`, RAR `Rar!`, gambar via Pillow), nama berkas dibersihkan,
  penyimpanan acak di luar web root, tidak dieksekusi/diekstrak.
- Rate limit login (cache DB); log gagal login.
- Kata sandi memakai hasher Django (PBKDF2/Argon2 bila tersedia).
- Ubah kata sandi mandiri oleh pengguna tidak termasuk versi pertama: reset hanya
  oleh Administrator (sandi sementara ditampilkan sekali, tanpa paksa ganti saat
  login pertama).
- `SECRET_KEY`, kredensial DB, kredensial Google dari `.env` (tidak di-commit).
- Header keamanan & `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` di produksi.
- Pratinjau hanya tipe aman (PDF/gambar) dengan nosniff.

## 13. Performa

- Indeks DB pada kolom pencarian/filter (lihat model), `select_related` untuk
  kategori/pengguna, `annotate(Count)` untuk jumlah lampiran, pagination.
- Agregasi dashboard via `values().annotate()` / `TruncMonth`; tidak ada query per
  baris di template.
- Unduhan via `FileResponse` streaming; unggahan chunked (heap kecil); SHA-256 dan
  scan streaming per potongan berkas.
- Static via WhiteNoise (manifest + compressed); cache pengaturan branding per request;
  target query halaman daftar/dashboard konstan (diuji `assertNumQueries`).
- Timeout Gunicorn/CloudPanel disesuaikan untuk unggahan besar.

## 14. Deployment CloudPanel

- CloudPanel: **Add Site → Create Python Site** (Python 3.12, App Port mis. 8000,
  domain + SSL Let's Encrypt). Site user: `/home/<siteuser>/htdocs/<domain>`.
- `deploy/cloudpanel/install.sh` (dijalankan sebagai site user di folder aplikasi):
  membuat `venv`, `pip install -r requirements.txt`, menyalin `.env.example` → `.env`
  bila belum ada, `migrate`, `collectstatic`, `check --deploy`, membuat admin pertama
  (interaktif), siap dijalankan ulang (idempoten).
- `gunicorn.conf.py` + unit systemd `simpan-surat.service` (Gunicorn bind
  `127.0.0.1:<app_port>`) dan `simpan-surat-worker.service` (`manage.py scan_worker`).
  Skrip `setup-systemd.sh` (root) mengisi user/path/port dan `enable --now`.
- Lampiran privat di luar `htdocs`, mis. `/home/<siteuser>/data/simpan-surat/private`
  (env `PRIVATE_STORAGE_ROOT`); CloudPanel Nginx default sudah reverse proxy ke app
  port; catatan vhost: `client_max_body_size` untuk potongan (default 4 MB → set 20m;
  skrip tidak mengubah Nginx otomatis, langkah ditulis di panduan).
- ClamAV: panduan `apt install clamav-daemon` + izin socket/port untuk site user;
  bila belum terpasang, lampiran tetap terkarantina (sesuai PRD) dan status terlihat
  di halaman Pengaturan.
- Backup: `deploy/cloudpanel/backup.sh` — dump MySQL (konsisten) + arsip folder privat,
  kompresi + enkripsi GPG (publik/penerima atau passphrase dari file env), rotasi 4
  salinan mingguan, cron Minggu 02:00 WIT; tujuan cadangan dapat diarahkan ke folder
  off-site (mount/SFTP/rsync via env `BACKUP_DEST`), `restore.sh`, dan panduan uji
  pemulihan. Asumsi operasional: deployer punya SSH site user dan akses root/sudo
  untuk unit systemd, ClamAV, dan vhost; bila tidak ada root, tersedia langkah manual
  di panduan (aplikasi tetap berjalan; worker/ClamAV menunggu sampai dipasang).
- `docs/DEPLOYMENT-CLOUDPANEL.md` berisi langkah lengkap (CloudPanel UI, `.env`,
  systemd, SSL, Google OAuth redirect URI, ClamAV, backup, troubleshooting).

## 15. Strategi Testing

- `pytest` + `pytest-django` + `pytest-cov`; database uji **MySQL** (XAMPP lokal).
- Cakupan:
  1. **Akun & autentikasi**: login username/email, sandi salah, akun nonaktif,
     rate limit, logout, log login; Google OAuth (mock alur/token): sukses,
     email tidak terdaftar, nonaktif, email belum terverifikasi, fitur nonaktif,
     google_sub bentrok, peran mengikuti akun.
  2. **RBAC**: matriks peran × endpoint (daftar, detail, unduh, pratinjau, tambah,
     ubah, hapus, pulihkan, dashboard, kategori, pengguna, log, pengaturan); cakupan
     tingkat akses; URL langsung lampiran; sangat rahasia hanya Admin buat; Petugas
     tidak bisa ubah setelah simpan; respons 404/403 yang benar; dashboard Pengguna
     diarahkan; redirect setelah login.
  3. **Model & bisnis**: soft delete/restore, manager aktif vs semua, ActivityLog
     append-only, kategori PROTECT, validasi form, nomor surat tidak unik, audit
     informasi.
  4. **Unggah & lampiran**: alur chunk penuh (mulai → potongan → selesai), urutan/offset
     salah ditolak, melebihi kuota 1 GB (setting diperkecil untuk uji) ditolak, ekstensi
     terlarang ditolak, ZIP berpassword ditolak, deteksi RAR berpassword (unit parser),
     SHA-256 benar, berkas staging yatim dibersihkan, konversi staging → Lampiran,
     hapus lampiran oleh Admin.
  5. **Pemindaian**: backend `dev-noop` (hanya DEBUG), clamd tidak tersedia →
     tetap `menunggu` (dengan backoff), bersih → `bersih`, terinfeksi → `ditolak` +
     berkas terhapus + log, galat permanen per-berkas (mis. terlalu besar/rusak) →
     `ditolak` + log, worker memproses antrean; `dev-noop` ditolak bila DEBUG=False.
  6. **Unduh/pratinjau**: hanya status bersih, izin peran, content-type &
     disposition benar, Range PDF, surat terhapus tidak bisa diakses, log rahasia.
  7. **Dashboard**: angka sesuai data uji per peran, filter tanggal, deret bulanan,
     kategori, sumber, persen, surat terbaru, log preview khusus admin.
  8. **Halaman lain**: pencarian/filter/pagination arsip; trash restore; kategori
     CRUD + proteksi hapus; pengguna CRUD + proteksi admin terakhir + reset sandi;
     log filter; pengaturan branding (nama, logo, warna, toggle Google) + disk usage;
     healthz; halaman galat.
  9. **Kualitas**: `manage.py check`, `check --deploy` (dengan setting produksi),
     jumlah query konstan pada daftar & dashboard, smoke semua halaman utama per peran
     mengembalikan 200, tidak ada error template.
- Uji manual: jalankan server lokal + `seed_demo`, cek halaman utama di desktop &
  viewport mobile, alur login/Google (bila kredensial diisi), unggah berkas contoh.

## 16. Keputusan yang Diambil Builder (dapat dikoreksi)

- Django 5.2 LTS + `mysqlclient`; Python 3.12+ (dev 3.13). Build baru dan bersih di
  folder proyek `H:\hasilll AI\arsip digital stkiphermon`; build lama di
  `H:\simpan-surat-digital-worktree` (SQLite, struktur berbeda) tidak dipakai dan
  tidak diubah.
- Database uji lokal: MySQL 8 / MariaDB 10.11+ portabel (bukan XAMPP MariaDB 10.4);
  konfigurasi via `.env` sehingga produksi memakai MySQL/MariaDB CloudPanel.
- Tailwind dikompilasi sekali ke `static/css/app.css`; aset vendor & font di-host
  sendiri (tanpa CDN).
- Grafik dashboard dibuat dengan HTML/CSS/SVG (tanpa pustaka chart).
- Seri "Terverifikasi" pada grafik = surat dengan ≥1 lampiran dan semua lampirannya
  berstatus `bersih`.
- Backend pindai `dev-noop` hanya aktif bila `DEBUG=True` untuk pengembangan/uji;
  produksi default `clamd`, lampiran tetap terkarantina bila pemindai tidak tersedia.
- Log unduhan dicatat untuk semua tingkat akses (lebih kaya dari minimum PRD);
  pembukaan surat Sangat Rahasia selalu dicatat.
- Potongan unggahan default 4 MB (env `UPLOAD_CHUNK_SIZE`); panduan CloudPanel
  menyertakan `client_max_body_size 20m`.
- Pratinjau inline hanya PDF & gambar; ZIP/RAR hanya diunduh.
- Lampiran yang gagal dipindai secara permanen (terlalu besar untuk ClamAV, rusak,
  tidak bisa diperiksa lengkap) berstatus `ditolak`; hanya kondisi pemindai tidak
  tersedia yang membuat lampiran tetap `menunggu` di karantina.
- Ubah kata sandi mandiri tidak ada di versi pertama; reset hanya oleh Administrator.
- Logo default memakai dua PNG unggahan pengguna; dapat diganti dari Pengaturan.
- Perintah `seed_demo` (khusus pengembangan) menyediakan data contoh dari desain.
- Bahasa Indonesia, zona waktu WIT.

## 17. Yang Tersisa untuk Builder

- Menyusun rencana implementasi bertahap (skema → auth/RBAC → arsip → unggah/scan →
  dashboard → halaman admin → deployment → testing → dokumentasi).
- Detail mikro visual (spesifikasi tepat tiap komponen dari file HTML referensi),
  teks pesan validasi/empty state, dan polish responsif.
- Menulis kode, migrasi, template, aset statis, skrip deployment, dokumentasi,
  dan seluruh testing lalu menjalankannya sampai hijau.
