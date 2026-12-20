# Simpan Surat Digital — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Membangun aplikasi arsip surat digital Django + MySQL (HTMX + Alpine.js + Tailwind) sesuai desain yang disetujui, lengkap dengan testing otomatis dan paket deployment CloudPanel.

**Architecture:** Satu proyek Django 5.2 LTS (settings `config.settings.{base,dev,prod,test}`), template server-rendered dengan HTMX/Alpine, aset mandiri tanpa CDN, lampiran privat di luar web root via `PrivateStorage`, unggah chunked → karantina → ClamAV, 4 peran RBAC, log append-only, deploy Gunicorn + systemd di belakang Nginx CloudPanel.

**Tech Stack:** Python 3.12+ (dev 3.13), Django 5.2 LTS, MySQL 8 / MariaDB 10.11+ (driver `mysqlclient`), HTMX 2, Alpine.js 3, Tailwind CSS 3.4 (build), Lucide, Authlib (Google OAuth), rarfile, Pillow, WhiteNoise, Gunicorn, pytest + pytest-django.

**Spec:** `docs/superpowers/specs/2026-12-20-simpan-surat-digital-design.md`

## Global Constraints

- Root proyek: `H:\hasilll AI\arsip digital stkiphermon` (semua path relatif terhadap ini).
- Django 5.2 LTS (`Django==5.2.*`), `AUTH_USER_MODEL = 'accounts.User'`, `TIME_ZONE = 'Asia/Jayapura'`, `LANGUAGE_CODE = 'id'`, `USE_TZ = True`.
- MySQL/MariaDB saja (dev/test: server portabel 127.0.0.1:3307; prod: env). Tanpa SQLite.
- Batas total lampiran per surat: `1 GiB = 1,073,741,824` byte (setting `LAMPIRAN_MAKS_TOTAL_BYTES`).
- Whitelist ekstensi: `pdf doc docx xls xlsx ppt pptx txt odt ods odp jpg jpeg png webp gif zip rar`.
- Status scan: `menunggu` (karantina) → `memindai` → `bersih` | `ditolak`. Hanya `bersih` yang boleh diunduh/dipratinjau.
- `SCAN_BACKEND=dev-noop` hanya boleh saat `DEBUG=True`; produksi default `clamd`.
- Tanpa CDN saat runtime: font, JS, ikon, CSS dari `static/`. Tanpa MFA. Tanpa self-service ubah kata sandi. Tanpa hapus permanen.
- Bahasa UI Indonesia; format tanggal `DD MMM YYYY` (bulan: Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des); angka ribuan `1.248`; desimal koma `34,6%`; ukuran berkas `12,4 MB`.
- Semua mutasi via POST + CSRF. Otorisasi selalu di server; objek tidak berizin → 404.
- Warna desain: primary `#0E2841`, accent `#FFD100`, surface `#FFFFFF`, surface-muted `#F5F7FA`, outline `#E2E8F0`, outline-strong `#D1D5DB`, on-surface `#1A202C`, on-surface-variant `#5B6B82`, success `#DCFCE7`/`#166534`, warning `#FEF9C3`/`#854D0E`, error `#FEE2E2`/`#991B1B`, error-solid `#DC2626`, info `#DBEAFE`/`#1D4ED8`.
- Referensi visual: `H:\hasilll AI\stitch_simpan_surat_digital_portal\w_*\code.html` dan `simpan_surat_digital_design_system.md`. Logo sumber: `H:\with AI\Logo Simpan Surat Digital halaman login.png` (vertikal) dan `H:\with AI\Logo Simpan Surat Digital halaman, dasboard.png` (horizontal).
- Setiap task diakhiri `git commit` (repo di-init di Task 1). Jalankan test dengan `python -m pytest ... -q` (venv `.venv`).

## Review Focus

1. **Unggah terputus/duplikat/kedaluwarsa:** chunk offset salah, chunk diulang, staging kedaluwarsa atau milik pengguna lain → ditolak dengan pesan jelas tanpa merusak berkas (test di Task 7: `test_potongan_offset_salah_ditolak`, `test_potongan_pengguna_lain_404`, `test_unggahan_kedaluwarsa_ditolak`).
2. **Akuntansi kuota 1 GB saat edit:** lampiran lama + staging baru dihitung bersama; berkas `ditolak` tidak dihitung; total tepat 1 GB diterima, lebih 1 byte ditolak (Task 7 `test_kuota_memperhitungkan_lampiran_lama`, `test_kuota_ditolak_tidak_dihitung`; Task 8 `test_tambah_lampiran_edit_melebihi_kuota_ditolak`).
3. **Nama berkas berbahaya:** `../../evil.pdf`, `laporan.php.pdf`, nama sangat panjang/unicode dipakai untuk path → berkas selalu disimpan di bawah `PRIVATE_STORAGE_ROOT` dengan nama aman (Task 7 `test_nama_berkas_traversal_dinormalkan`, Task 6 `test_unduh_content_disposition_aman`).
4. **ClamAV tidak tersedia vs galat permanen:** koneksi gagal → tetap `menunggu` + backoff; berkas terlalu besar/rusak/ERROR dari clamd → `ditolak`; worker tidak crash (Task 7 `test_clamd_mati_tetap_menunggu_dan_backoff`, `test_clamd_error_permanen_ditolak`, `test_worker_lanjut_setelah_galat`).
5. **Filter & pagination:** karakter `%`, `_`, kutip, dan unicode di pencarian tidak error; pagination mempertahankan semua parameter filter (Task 5 `test_cari_karakter_khusus_aman`, `test_pagination_mempertahankan_filter`).

---

## Peta Berkas Akhir

```
manage.py  pytest.ini  requirements.txt  requirements-dev.txt  package.json  .gitignore  .env.example  README.md
config/{__init__,urls,wsgi,asgi}.py  config/settings/{__init__,base,dev,prod,test}.py
apps/core/{__init__,apps,models,views,context_processors,storage}.py
apps/core/templatetags/ui.py
apps/accounts/{__init__,apps,models,backends,permissions,forms,views,urls,google}.py
apps/accounts/management/commands/buat_admin.py
apps/arsip/{__init__,apps,models,konstanta,akses,forms,urls}.py
apps/arsip/services/{__init__,log,unggahan,scan,dashboard}.py
apps/arsip/views/{__init__,beranda,dashboard,surat,unggahan,sampah,kategori,log,pengaturan}.py
apps/arsip/management/commands/{scan_worker,bersihkan_unggahan,seed_demo}.py
templates/{base,base_auth,403,404,500}.html  templates/partials/*.html
templates/accounts/{login,pengguna_daftar,pengguna_form}.html
templates/arsip/{dashboard,surat_daftar,surat_daftar_umum,_tabel_surat,surat_form,surat_detail,sampah,kategori_daftar,kategori_form,log,pengaturan,_unggahan_item}.html
static/{css/app.css,js/app.js,js/upload.js,vendor/{htmx.min.js,alpine.min.js,lucide.min.js},fonts/*.woff2,img/branding/*.png}
static_src/{tailwind.config.js,css/input.css}
deploy/cloudpanel/{install.sh,.env.example,gunicorn.conf.py,simpan-surat.service.tpl,simpan-surat-worker.service.tpl,setup-systemd.sh,backup.sh,restore.sh,backup.env.example}
docs/{DEPLOYMENT-CLOUDPANEL.md,OPERATIONS.md}
tests/{conftest.py,core/*,accounts/*,arsip/*}
```

---

### Task 1: Bootstrap proyek, database MySQL lokal, dan pipeline aset

**Files:**
- Create: `.gitignore`, `requirements.txt`, `requirements-dev.txt`, `package.json`, `.env.example`, `.env`, `pytest.ini`, `manage.py`, `config/**`, `apps/{core,accounts,arsip}/__init__.py` + `apps.py`, `static_src/tailwind.config.js`, `static_src/css/input.css`, `tests/core/test_health.py`, `tests/conftest.py`
- Create vendor/aset: `static/vendor/htmx.min.js`, `static/vendor/alpine.min.js`, `static/vendor/lucide.min.js`, `static/fonts/*.woff2`, `static/img/branding/logo-vertikal.png`, `static/img/branding/logo-horizontal.png`, `static/css/app.css`

**Interfaces:**
- Produces: `python manage.py check` jalan di MySQL; `GET /healthz/` → `{"status":"ok","db":"ok","waktu":"<iso>"}` (200); `pytest tests/core/test_health.py` hijau; `python -m pytest` terkonfigurasi via `pytest.ini` (`DJANGO_SETTINGS_MODULE=config.settings.test`).

- [ ] **Step 1: Siapkan database MySQL lokal portabel** — unduh MariaDB 10.11+ winx64 zip (archive.mariadb.org) ke `.tools/mariadb/`, inisialisasi datadir `.tools/mariadb-data` (`mariadb-install-db.exe --auth-root-authentication-method=normal`), jalankan `mariadbd.exe --port=3307 --bind-address=127.0.0.1` di latar, verifikasi `mariadb.exe -u root -h 127.0.0.1 -P 3307 -e "SELECT VERSION()"` ≥ 10.11, buat database `simpan_surat`. Skrip bantu: `scripts/dev_db.ps1` (`start|stop|status`).
- [ ] **Step 2: Init git & venv** — `git init`; buat `.venv` Python 3.13; tulis `requirements.txt`:

```
Django==5.2.*
mysqlclient>=2.2.7
Pillow>=10.4
python-dotenv>=1.0
Authlib>=1.3
requests>=2.32
rarfile>=4.2
whitenoise>=6.7
gunicorn>=23.0
```
`requirements-dev.txt`: `-r requirements.txt`, `pytest>=8`, `pytest-django>=4.9`, `pytest-cov>=5`. Install keduanya.

- [ ] **Step 3: Tulis konfigurasi proyek** — `config/settings/base.py` membaca `.env` via `python-dotenv`; variabel env: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` (koma), `DJANGO_CSRF_TRUSTED_ORIGINS`, `DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT`, `PRIVATE_STORAGE_ROOT`, `BRANDING_STORAGE_ROOT`, `LAMPIRAN_MAKS_TOTAL_BYTES`, `UPLOAD_CHUNK_MAX_BYTES` (default 8388608), `SCAN_BACKEND`, `SCAN_INLINE`, `CLAMD_HOST/CLAMD_PORT` (3310), `CLAMSCAN_BIN`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `APP_PORT`. `INSTALLED_APPS`: auth, contenttypes, sessions, messages, staticfiles, `apps.core`, `apps.accounts`, `apps.arsip` (tanpa `django.contrib.admin`). `MIDDLEWARE`: Security, Session, Common, Csrf, Authentication, Messages, Clickjacking, WhiteNoise. `TEMPLATES` `DIRS=[BASE_DIR/'templates']`, context processors `django.template.context_processors.request`, `django.contrib.auth.context_processors.auth`, `django.contrib.messages.context_processors.messages`, `apps.core.context_processors.branding`. `AUTH_USER_MODEL='accounts.User'`, `AUTHENTICATION_BACKENDS=['apps.accounts.backends.EmailOrUsernameBackend']`, `LOGIN_URL='/masuk/'`, `LOGIN_REDIRECT_URL='/'`, `LOGOUT_REDIRECT_URL='/masuk/'`. DB MySQL dengan `OPTIONS={'charset':'utf8mb4','init_command':"SET sql_mode='STRICT_TRANS_TABLES'"}`. `STATIC_URL='/static/'`, `STATICFILES_DIRS=[BASE_DIR/'static']`, `STATIC_ROOT=BASE_DIR/'staticfiles'`. `dev.py`: `DEBUG=True`, `SCAN_BACKEND='dev-noop'`, `SCAN_INLINE=True`, cache LocMem, `ALLOWED_HOSTS=['*']`. `prod.py`: `DEBUG=False`, cache `DatabaseCache` `LOCATION='cache_tabel'`, `SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO','https')`, cookie `Secure`, `SECURE_HSTS_SECONDS=31536000`, `X_FRAME_OPTIONS='SAMEORIGIN'`, `SECURE_CONTENT_TYPE_NOSNIFF=True`, `SECURE_REFERRER_POLICY='same-origin'`, WhiteNoise `CompressedManifestStaticFilesStorage`. `test.py`: `DEBUG=False`, `SCAN_BACKEND='dev-noop'`, `SCAN_INLINE=True`, `PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher']`, cache LocMem, `ALLOWED_HOSTS=['testserver','localhost']`, DB dari env dev. `manage.py` default `config.settings.dev`; `wsgi.py`/`asgi.py` → `config.settings.prod`.
- [ ] **Step 4: Tulis `callable` health** — `apps/core/views.py: healthz(request) -> JsonResponse`: `SELECT 1`, status 200 `{"status":"ok","db":"ok","waktu": timezone.now().isoformat()}`; bila DB gagal 503 `{"status":"error","db":"error"}`. `config/urls.py`: `path('healthz/', healthz, name='healthz')`, `path('', include('apps.accounts.urls'))`, `path('', include('apps.arsip.urls'))` (urls apps dibuat minimal di task ini agar import tidak gagal).
- [ ] **Step 5: Test healthz** — `tests/core/test_health.py::test_healthz_ok` (GET 200, `status=='ok'`, `db=='ok'`), `::test_healthz_db_gagal_503` (mock `django.db.connection.cursor` raise OperationalError → 503). Jalankan: `python -m pytest tests/core/test_health.py -q` → gagal karena view belum ada; implementasi; jalankan lagi → PASS.
- [ ] **Step 6: Pipeline aset** — `package.json` scripts `"build:css": "tailwindcss -c static_src/tailwind.config.js -i static_src/css/input.css -o static/css/app.css --minify"`; devDependency `tailwindcss@^3.4.17`. `static_src/tailwind.config.js`: content `../templates/**/*.html`, `../apps/**/*.html`, `../static/js/**/*.js`; colors memakai CSS var (`primary: 'rgb(var(--c-primary) / <alpha-value>)'`, `accent`, `surface`, `on-primary-container: 'rgb(var(--c-primary) / <alpha-value>)'`, token lain sesuai Global Constraints); fontFamily display/headline Plus Jakarta Sans, body/label Inter, mono JetBrains Mono; fontSize display-md…mono-sm persis design system; borderRadius sm 4 DEFAULT 8 md 12 lg 16 full 9999px; spacing xs 4 sm 8 md 16 lg 24 xl 32 2xl 40 3xl 48; boxShadow `soft: '0 2px 8px rgba(14,40,65,0.06)'`, `lift: '0 4px 16px rgba(14,40,65,0.12)'`; transitionDuration state-change 120ms, surface-enter 220ms, surface-exit 150ms. `input.css`: `@tailwind base/components/utilities`; `:root{--c-primary:14 40 65;--c-accent:255 209 0;--c-surface:255 255 255}`; `@font-face` untuk 6 berkas woff2 (`/static/fonts/...`: Plus Jakarta Sans 600/700, Inter 400/500/600, JetBrains Mono 500); `@layer base` body `font-body antialiased bg-surface-muted text-on-surface`, `@media (prefers-reduced-motion: reduce)` mematikan transition/animation; `@layer components` kelas `.btn-primary`, `.btn-secondary`, `.btn-ghost`, `.input`, `.label-field`, `.card`, `.badge`, `.badge-umum/.badge-internal/.badge-rahasia`, `.table-arsip`, `.focus-ring` (sesuai token desain) agar template ringkas. Unduh aset: htmx 2.0.x (`unpkg.com/htmx.org@2/dist/htmx.min.js`), Alpine 3 (`unpkg.com/alpinejs@3.x.x/dist/cdn.min.js`), Lucide UMD (`unpkg.com/lucide@latest/dist/umd/lucide.min.js`), font woff2 dari Google Fonts CSS (UA Chrome agar dapat woff2), salin dua logo PNG `H:\with AI\...` ke `static/img/branding/logo-vertikal.png` dan `logo-horizontal.png`. Jalankan `npm install` lalu `npm run build:css` → `static/css/app.css` ada dan > 10 KB.
- [ ] **Step 7: Commit** — `git add -A && git commit -m "chore: bootstrap django project, mysql dev db, asset pipeline"`.

---

### Task 2: Model data inti + migrasi + autentikasi backend + perintah admin

**Files:**
- Create: `apps/accounts/models.py`, `apps/accounts/backends.py`, `apps/accounts/management/commands/buat_admin.py`, `apps/core/models.py`, `apps/core/storage.py`, `apps/arsip/konstanta.py`, `apps/arsip/models.py`, `apps/arsip/apps.py`, migrasi awal ketiga app
- Test: `tests/accounts/test_models.py`, `tests/core/test_pengaturan.py`, `tests/arsip/test_models.py`

**Interfaces:**
- `accounts.User(AbstractUser)`: field `nama_lengkap` (150, blank), `role` (choices `Role`: ADMIN `'admin'`, PETUGAS `'petugas'`, PIMPINAN `'pimpinan'`, PENGGUNA `'pengguna'`; default PENGGUNA, db_index), `email` unique, `google_sub` (255, null, blank, unique). Properti: `nama_tampil -> str` (nama_lengkap atau username), `inisial -> str`, `peran_label -> str`, `is_admin/is_petugas/is_pimpinan/is_pengguna -> bool`.
- `accounts.backends.EmailOrUsernameBackend(ModelBackend).authenticate(request, username=None, password=None, **kwargs) -> User|None`: cocok `username__iexact` ATAU `email__iexact`; cek password; hormati `is_active`.
- `core.models.Pengaturan`: singleton pk=1; field `nama_aplikasi` (default `"Simpan Surat Digital — STKIP Hermon Timika"`), `logo_vertikal`/`logo_horizontal` (ImageField blank, storage ke `BRANDING_STORAGE_ROOT`, upload_to `branding/`), `warna_primary='#0E2841'`, `warna_accent='#FFD100'`, `warna_surface='#FFFFFF'` (validator regex hex 6 digit), `google_login_aktif=False`, `updated_at`, `updated_by` FK null. Classmethod `load() -> Pengaturan` (get_or_create pk=1 + cache `cache.get_or_set('pengaturan', ..., 300)`; `save()` hapus cache & paksa pk=1). Properti `primary_rgb/accent_rgb/surface_rgb -> str` ("14 40 65"); `google_siap -> bool` (`google_login_aktif and bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)`).
- `core.storage.PrivateStorage(FileSystemStorage)`: `location = settings.PRIVATE_STORAGE_ROOT`, `base_url = None`.
- `arsip.konstanta`: `EKSTENSI_DIIZINKAN: dict[str,str]` (ext → kategori `dokumen|gambar|arsip`), `TIPE_PRATINJAU_INLINE = {'pdf','jpg','jpeg','png','webp','gif'}`, `MAKS_PER_SURAT = 1024**3`.
- `arsip.models.Kategori`: `nama` unique 100, `deskripsi` text blank, `created_at`, `updated_at`.
- `arsip.models.Surat`: field persis spec §8.3; `SuratManager` (get_queryset filter `deleted_at__isnull=True`); `Surat.all_objects` manager semua; `SuratQuerySet` method `cari(q)`, `terlihat_oleh(user)`, `dengan_jumlah_lampiran()`. `Surat.hapus_lunak(user)`, `Surat.pulihkan()` mengisi field soft delete.
- `arsip.models.Lampiran`: field spec §8.4 (`file` via `PrivateStorage`, `nama_asli`, `ukuran`, `ekstensi`, `mime_type`, `sha256`, `status_scan` choices `StatusScan` MENUNGGU/MEMINDAI/BERSIH/DITOLAK, `alasan_ditolak`, `scan_selesai_at`, `diunggah_oleh`, `created_at`); properti `boleh_diunduh -> bool`.
- `arsip.models.UnggahanSementara`: `id` UUIDField pk default uuid4, `pengguna` FK, `nama_asli`, `ukuran_diklaim`, `ukuran_diterima` (default 0), `ekstensi`, `mime_type`, `file` (PrivateStorage, upload_to `staging/`), `sha256` blank, `status` choices `StatusUnggahan` (MENGUNGGAH `'mengunggah'`, MENUNGGU, MEMINDAI, BERSIH, DITOLAK), `alasan_ditolak` blank, `scan_percobaan` default 0, `scan_berikutnya_pada` null, `dibuat_pada` auto_now_add, `kedaluwarsa_pada` (default now+24h).
- `arsip.models.ActivityLog`: field spec §8.6 + `JenisAktivitas` TextChoices (semua kode di spec §8.6). Append-only: `save()` raise `AppendOnlyError` bila `not self._state.adding`; `delete()` raise; manager `objects = ActivityLogManager()` dengan `update()`/`delete()` raise.
- `buat_admin`: baca env `ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD` atau argumen `--username --email --password --nama`; membuat user role admin (idempoten: update bila ada).

- [ ] **Step 1: Tulis test model** (gagal dulu): `test_user_email_unik_case_insensitive`, `test_user_role_default_pengguna`, `test_inisial_nama`, `test_backend_login_username_dan_email_case_insensitive`, `test_backend_tolak_nonaktif`; `test_pengaturan_singleton_dan_cache` (dua `load()` satu query; `save()` invalidasi), `test_pengaturan_warna_validasi`, `test_google_siap_butuh_env_dan_toggle`; `test_surat_soft_delete_manager` (objek hilang dari `objects`, ada di `all_objects`, muncul lagi setelah `pulihkan`), `test_kategori_protect_dari_hapus_saat_dipakai`, `test_activitylog_append_only` (create ok; ubah/delete/queryset.update/delete raise), `test_unggahan_id_uuid_dan_kedaluwarsa_default`.
- [ ] **Step 2: Jalankan test → FAIL** — `python -m pytest tests/accounts tests/core tests/arsip/test_models.py -q`.
- [ ] **Step 3: Implementasi** model, backend, konstanta, storage, command `buat_admin`, lalu `python manage.py makemigrations core accounts arsip` dan `python manage.py migrate`.
- [ ] **Step 4: Jalankan test → PASS** — perintah Step 2 → semua lulus di MySQL.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: core models, custom user, auth backend, mysql migrations"`.

---

### Task 3: Login (username/email), rate limit, logout, dan Google OAuth

**Files:**
- Create: `apps/accounts/forms.py` (`LoginForm`), `apps/accounts/keamanan.py`, `apps/accounts/google.py`, `apps/accounts/permissions.py`, `apps/accounts/views.py`, `apps/accounts/urls.py`, `apps/arsip/services/log.py`, `apps/arsip/akses.py` (stub `url_beranda`), `templates/base_auth.html`, `templates/accounts/login.html`
- Test: `tests/accounts/test_login.py`, `tests/accounts/test_google.py`, `tests/arsip/test_log_service.py`

**Interfaces:**
- `accounts.keamanan`: `MAKS_GAGAL = 5`, `JENDELA_DETIK = 900`; `login_diblokir(identifier: str, ip: str|None) -> bool`; `catat_gagal_login(identifier, ip) -> int` (naikkan hitungan, set timeout jendela); `bersihkan_gagal_login(identifier, ip) -> None`. Kunci cache `login_gagal:<sha256(identifier.lower()+"|"+ip)[:32]>`.
- `accounts.permissions`: `peran_wajib(*peran: str)` decorator (anonim → redirect `LOGIN_URL` dengan `next`; peran salah → `PermissionDenied`); `url_beranda(user) -> str` (Pengguna → `reverse('arsip:daftar')`, lainnya → `reverse('arsip:dashboard')`).
- `arsip.akses`: (dibuat lengkap di Task 5; Task 3 hanya `url_beranda` memakai `accounts.permissions.url_beranda`).
- `arsip.services.log`: `catat_aktivitas(user, jenis, *, objek_tipe='', objek_id='', objek_label='', ringkasan='', ip=None) -> ActivityLog` (potong ringkasan 500, objek_label 255); `log_dari_request(request, jenis, **kw) -> ActivityLog` (user `request.user` bila terautentikasi else `None`, `ip=ip_klien(request)`); `ip_klien(request) -> str|None` (ambil IP pertama `X-Forwarded-For` bila ada, else `REMOTE_ADDR`).
- `accounts.google`: `class GoogleDitolak(Exception)` (atribut `pesan`); `google_mulai(request)` (view GET → redirect Google; 404 bila `not Pengaturan.load().google_siap`); `google_callback(request)` (GET); `tukar_kode_google(request) -> dict` (validasi `state` sesi, tukar kode + PKCE `code_verifier`, kembalikan userinfo); `selesai_login_google(request, userinfo: dict) -> User` (wajib `email_verified` truthy; email cocok `email__iexact` ke user aktif; tautkan `google_sub` bila kosong; bila sudah terisi berbeda → `GoogleDitolak`; pesan tidak terdaftar/nonaktif: `"Akun Google ini belum terdaftar atau nonaktif. Hubungi Administrator."`).
- Rute (`accounts`): `masuk/` name `masuk`, `keluar/` name `keluar` (POST), `auth/google/` name `google_mulai`, `auth/google/callback/` name `google_callback`.
- Perilaku login: POST sukses → `catat_aktivitas(LOGIN_SUKSES)`, `bersihkan_gagal_login`, `login()`, redirect `next` aman (`url_has_allowed_host_and_scheme`) atau `url_beranda`. Gagal → `catat_gagal_login`, `LOGIN_GAGAL` (ringkasan `"Kata sandi salah"`), pesan form `"Username/email atau kata sandi salah."`. Diblokir → pesan `"Terlalu banyak percobaan masuk. Coba lagi beberapa menit lagi."` + `LOGIN_GAGAL` ringkasan `"Diblokir sementara"`. Google sukses → `LOGIN_GOOGLE` ringkasan `"Masuk via Google"`; ditolak → `LOGIN_GAGAL` ringkasan pesan + `messages.error`.

- [ ] **Step 1: Test gagal dulu** — `tests/accounts/test_login.py`: `test_login_page_tampil` (200, ada "Masuk dengan Google" hanya bila `google_login_aktif` + env diset), `test_login_username_sukses_redirect_admin_ke_dashboard`, `test_login_email_sukses_pengguna_ke_arsip`, `test_login_sandi_salah_dan_log`, `test_login_akun_nonaktif_ditolak`, `test_rate_limit_setelah_5_gagal` (percobaan ke-6 status 200 + pesan blokir, user benar pun ditolak), `test_login_next_tidak_aman_diabaikan`, `test_logout_post_dan_get_ditolak_405`. `tests/accounts/test_google.py` (patch `apps.accounts.google.tukar_kode_google`): `test_google_nonaktif_404`, `test_google_sukses_tautkan_sub_dan_login`, `test_google_email_tidak_terdaftar_ditolak`, `test_google_akun_nonaktif_ditolak`, `test_google_email_belum_verifikasi_ditolak`, `test_google_sub_berbeda_ditolak`, `test_google_peran_mengikuti_akun`. `tests/arsip/test_log_service.py::test_catat_aktivitas_snapshot_dan_truncate`, `::test_ip_klien_forwarded_for`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/accounts tests/arsip/test_log_service.py -q`.
- [ ] **Step 3: Implementasi** modul di atas. `google.py` memakai Authlib `OAuth` yang didaftarkan per-panggilan (`oauth_google() -> AsyncOAuth2Client` sinkron via `authlib.integrations.django_client.OAuth`); `authorize_redirect`/`fetch_token` ke `https://accounts.google.com/o/oauth2/v2/auth` dan `https://oauth2.googleapis.com/token` dengan `code_challenge_method='S256'`, `nonce`, `state`, `code_verifier` disimpan di sesi (`google_state`, `google_nonce`, `google_code_verifier`), `redirect_uri = request.build_absolute_uri(reverse('accounts:google_callback'))`; userinfo diambil dari `token['userinfo']` atau `GET https://openidconnect.googleapis.com/v1/userinfo` dengan Bearer token. Template login mengikuti `w_01_login_page/code.html`: strip aksen atas (1/3 emas), kartu 440px `rounded-lg` (16px), logo vertikal (`pengaturan.logo_vertikal.url` bila ada, else `static/img/branding/logo-vertikal.png`), judul "SIMPAN SURAT" + garis emas "DIGITAL" + "STKIP Hermon Timika", divider, tombol Google (ikon G inline SVG + "Masuk dengan Google"), pemisah "atau", field `Username / Email` + `Password` (toggle mata Alpine), tombol `Masuk`, pesan galat, catatan "Hubungi Administrator untuk akses akun atau reset kata sandi.", footer `© 2026 STKIP Hermon Timika • Sistem Arsip Surat Digital`. (Catatan MFA di desain tidak ditampilkan.)
- [ ] **Step 4: Jalankan test → PASS** — perintah Step 2.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: login, rate limit, logout, google oauth, activity log service"`.

---

### Task 4: Kerangka UI (shell, sidebar/topbar, toast, filter format, context processor, halaman galat)

**Files:**
- Create: `apps/core/context_processors.py`, `apps/core/templatetags/__init__.py`, `apps/core/templatetags/ui.py`, `templates/base.html`, `templates/partials/{_sidebar,_topbar,_messages,_badge_akses,_pagination,_empty_state}.html`, `templates/403.html`, `templates/404.html`, `templates/500.html`, `static/js/app.js`, `apps/arsip/views/__init__.py`, `apps/arsip/views/beranda.py`, `apps/arsip/urls.py` (rute beranda dulu)
- Test: `tests/core/test_ui_tags.py`, `tests/core/test_shell.py`

**Interfaces:**
- `core.context_processors.branding(request) -> dict`: `pengaturan` (`Pengaturan.load()`), `google_siap`, `jumlah_sampah` (int; `Surat.all_objects.filter(deleted_at__isnull=False).count()` hanya bila `request.user` terautentikasi dan `is_admin`, else 0; 0 bila `request.path.startswith('/static/')`).
- Filter `{% load ui %}`: `angka(value)` → `"1.248"`; `ukuran_berkas(bytes)` → `"12,4 MB"` (satuan B/KB/MB/GB, 1 desimal koma untuk KB+); `tgl(value)` → `"18 Des 2026"`; `tgl_waktu(value)` → `"18 Des 2026, 14:02 WIT"`; `tgl_waktu_detik(value)` → `"2026-12-20 09:14:22"`; `persen(value)` → `"34,6%"` (1 desimal koma, contoh 34.58 → "34,6%", 48.0 → "48,0%"); `persen_lebar(value)` → string CSS width memakai `persen` (mis. `"width: 48,1%"` tidak valid → pakai titik: `"48.1%"`); `warna_akses(tingkat)` → kelas badge (`badge-umum|badge-internal|badge-rahasia`); `label_akses(tingkat)` → `"Umum|Internal|Sangat Rahasia"`; `label_sumber(kode)` → `"Email|WhatsApp|Scan/Dokumen"`; `label_status(status)` → `"Bersih|Karantina|Memindai|Ditolak"`; `inisial_nama(nama)`.
- `base.html` blok: `{% block title %}`, `{% block judul %}`, `{% block konten %}`; variabel `judul_halaman` opsional; `<style>:root{--c-primary: {{ pengaturan.primary_rgb }}; --c-accent: {{ pengaturan.accent_rgb }}; --c-surface: {{ pengaturan.surface_rgb }};}</style>`; body `x-data="{ drawer:false }"`; sidebar `w-60` fixed di desktop (`lg:flex`), drawer overlay di mobile (`<lg`); topbar `h-16 sticky`; semua skrip vendor + `app.js` di akhir body (`defer`).
- `partials/_sidebar.html`: band logo putih + border bawah emas 3px (logo horizontal `pengaturan.logo_horizontal.url` bila ada else `static/img/branding/logo-horizontal.png`, teks "Simpan Surat Digital" + garis emas + "STKIP HERMON TIMIKA"); menu per peran: Dashboard (`arsip:dashboard`, admin/petugas/pimpinan), Arsip Surat (`arsip:daftar`, semua), Tambah Surat (`arsip:tambah`, admin/petugas), Kotak Sampah (`arsip:sampah`, admin, badge `jumlah_sampah` bila > 0), label "Administrasi" + Kategori (`arsip:kategori_daftar`), Pengguna & Peran (`accounts:pengguna_daftar`), Log Aktivitas (`arsip:log`), Pengaturan & Branding (`arsip:pengaturan`) khusus admin; item aktif: `bg-on-primary/10 border-l-[3px] border-accent text-on-primary` + ikon `text-accent`; ikon Lucide (`layout-dashboard, archive, file-plus-2, trash-2, tags, users, scroll-text, settings`); tombol `Keluar` (form POST `accounts:keluar`) di dasar sidebar `bg-error/15 text-error`.
- `partials/_topbar.html`: tombol hamburger (mobile), judul halaman, badge peran (`bg-primary text-on-primary rounded-full`), form pencarian cepat GET `arsip:daftar` input `q` placeholder "Cari cepat nomor atau perihal..." (tersembunyi di mobile kecil), avatar inisial + nama (`hidden sm:inline`).
- `partials/_messages.html`: toast `fixed top-4 right-4 z-50` (Alpine `x-data="{show:true}" x-init="setTimeout(()=>show=false,5000)"`), warna per tag (success hijau, error merah, warning kuning, info biru), tombol tutup.
- `app.js`: `document.addEventListener('alpine:init', ...)` mendaftarkan komponen `konfirmasiModal` (state buka/tutup, judul, aksi) dan meneruskan `lucide.createIcons()` setelah `DOMContentLoaded` dan `htmx:afterSwap`; `lucide` dimuat sebelum `app.js`? Urutan skrip: `lucide.min.js`, `htmx.min.js`, `app.js` (defer), `alpine.min.js` (defer) — `app.js` harus mendaftarkan listener `alpine:init` sebelum Alpine berjalan (defer menjaga urutan eksekusi).
- Halaman galat: 403 "Akses Ditolak", 404 "Halaman Tidak Ditemukan", 500 "Terjadi Kesalahan" — kartu terpusat dengan tombol kembali; `handler403/404/500` di `config/urls.py` memakai template tersebut.

- [ ] **Step 1: Test gagal dulu** — `tests/core/test_ui_tags.py`: `test_angka_ribuan`, `test_ukuran_berkas_satuan`, `test_tgl_indonesia`, `test_tgl_waktu_wit`, `test_persen_koma`, `test_label_dan_warna_akses`. `tests/core/test_shell.py`: `test_context_processor_menyediakan_pengaturan_dan_sampah_admin` (admin dengan 2 surat terhapus → `jumlah_sampah == 2`; petugas → 0), `test_halaman_404_memakai_template` (GET `/tidak-ada/` → 404, berisi "Halaman Tidak Ditemukan").
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/core -q`.
- [ ] **Step 3: Implementasi** semua berkas di atas; `arsip/views/beranda.py`: `@login_required def beranda(request): return redirect(url_beranda(request.user))` dengan nama URL `arsip:beranda` path `''`.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: app shell, sidebar, topbar, ui filters, error pages"`.

---

### Task 5: Matriks akses + Daftar Arsip Surat (staf & pengguna) dengan filter, pencarian, pagination

**Files:**
- Create: `apps/arsip/akses.py`, `apps/arsip/forms.py` (`FilterSuratForm`), `apps/arsip/views/surat.py` (`daftar`), `templates/arsip/surat_daftar.html`, `templates/arsip/surat_daftar_umum.html`, `templates/arsip/_tabel_surat.html`, `templates/arsip/_tabel_surat_umum.html`, `templates/partials/_pagination.html`, `templates/partials/_empty_state.html`, `templates/partials/_badge_akses.html`
- Modify: `apps/arsip/urls.py`, `apps/accounts/permissions.py` (bila perlu)
- Test: `tests/arsip/test_akses.py`, `tests/arsip/test_daftar.py`

**Interfaces:**
- `arsip.akses`: `tingkat_terlihat(user) -> tuple[str, ...]` (admin & pimpinan: semua; petugas: `(UMUM, INTERNAL)`; pengguna/anon: `(UMUM,)`); `surat_terlihat_qs(user, qs=None) -> QuerySet[Surat]` (default `Surat.objects.all()`, filter `tingkat_akses__in`); `boleh_lihat_surat(user, surat) -> bool` (terautentikasi, `surat.deleted_at is None`, tingkat terlihat); `boleh_tambah_surat(user) -> bool` (admin/petugas); `boleh_ubah_surat(user, surat) -> bool` (admin); `boleh_kelola(user) -> bool` (admin); `boleh_unduh_lampiran(user, lampiran) -> bool` (`boleh_lihat_surat(user, lampiran.surat)`).
- `arsip.forms.FilterSuratForm(forms.Form)` field: `q` (CharField), `kategori` (ModelChoiceField `Kategori.objects.order_by('nama')`, empty "Semua Kategori"), `sumber` (ChoiceField `[('', 'Semua Sumber')] + SumberPenerimaan.choices`), `akses` (ChoiceField; pilihan diisi di `__init__(user)` hanya tingkat yang boleh dilihat + "Semua"), `dari`, `sampai` (DateField), `per` (ChoiceField 10/25/50 default 10). Method `terapkan(qs, user) -> QuerySet[Surat]`: `cari(q)` untuk `q`; filter `kategori_id`, `sumber`, `tingkat_akses` (hanya bila ada di tingkat terlihat), `tanggal_diterima__gte/__lte`; order `-tanggal_diterima, -id`.
- View `daftar` (`GET /surat/`, `@login_required`): qs `surat_terlihat_qs(user, Surat.objects.dengan_jumlah_lampiran()).select_related('kategori')`; validasi form; paginate (`Paginator`, `page` GET aman); template `arsip/surat_daftar_umum.html` bila `user.is_pengguna` else `arsip/surat_daftar.html`; bila header `HX-Request: true` render hanya partial tabel (`_tabel_surat_umum.html` / `_tabel_surat.html`); konteks: `page_obj`, `total` (=paginator.count), `mulai`/`akhir` (start_index/end_index), `querystring` (tanpa `page`), `filter` (form), `per`, `boleh_tambah`. Query count halaman ≤ 10.
- Template staf `surat_daftar.html` (desain `w_04` + kartu mobile `w_04m`): heading "Arsip Surat" + subjudul "Kelola seluruh surat masuk digital dan lokasi arsip fisik STKIP Hermon Timika."; tombol "Tambah Surat Baru" (`arsip:tambah`) hanya `boleh_tambah`; kartu filter `<form method="get" hx-get="{% url 'arsip:daftar' %}" hx-target="#hasil-surat" hx-push-url="true" hx-trigger="change from:select, change from:input[type=date], submit, keyup changed delay:400ms from:input[type=search]">` field Pencarian (`type=search` name `q`, placeholder "Cari nomor surat, perihal, pengirim, atau lokasi fisik..."), Kategori, Sumber, Tingkat Akses, tombol Reset (link `arsip:daftar`); `#hasil-surat` berisi tabel desktop (`hidden lg:block`): kolom Nomor Surat (font-mono primary font-semibold), Perihal, Pengirim, Tgl Diterima (`tgl`), Sumber, Akses (badge via `warna_akses`/`label_akses`), Lokasi Fisik, Berkas (ikon paperclip + `jumlah_lampiran`), Aksi (tautan ikon `eye` ke `arsip:detail`, ikon `pencil` ke `arsip:ubah` hanya admin; aria-label "Lihat detail"/"Ubah surat"); kartu mobile (`lg:hidden`) per surat: nomor, badge akses, perihal, "pengirim • tgl", badge kategori, sumber, lokasi, jumlah berkas, tautan "Lihat Detail →"; footer: "Baris per halaman" select `per` (10/25/50, auto-submit) + teks "Menampilkan {mulai}–{akhir} dari {total} surat" + pagination pill (`Sebelumnya`, nomor halaman around current, `Berikutnya`; nonaktif bila tidak ada; mempertahankan `querystring`); empty state "Tidak ada surat yang cocok dengan filter." + tombol "Reset Filter".
- Template pengguna `surat_daftar_umum.html` (desain `w_02`): heading "Arsip Surat Umum" + subjudul "Menampilkan dokumen dengan tingkat akses Umum yang telah diverifikasi dan siap diakses oleh sivitas akademika."; filter Pencarian, Kategori, Sumber, Rentang Tanggal (`dari`–`sampai`), Reset Filter; tabel: Nomor Surat, Perihal, Pengirim, Tanggal Surat (`tgl`), Kategori, Lokasi Fisik, Lampiran (`{n} file`), Akses (badge Umum), Aksi (tautan "Lihat Detail"); pagination yang sama; tanpa tombol tambah.
- `partials/_pagination.html` menerima `page_obj`, `querystring`; tombol pill `rounded-full border border-outline`.

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_akses.py`: `test_tingkat_terlihat_per_peran`, `test_surat_terlihat_qs_per_peran`, `test_boleh_fungsi_per_peran`. `tests/arsip/test_daftar.py` (fixture data: 3 kategori, surat umum+internal+rahasia+terhapus): `test_admin_melihat_semua_aktif`, `test_petugas_tanpa_rahasia`, `test_pimpinan_melihat_semua`, `test_pengguna_hanya_umum_dan_template_umum` (judul "Arsip Surat Umum", tanpa tombol Tambah), `test_anonim_redirect_login`, `test_cari_nomor_perihal_pengirim_lokasi`, `test_filter_kategori_sumber_akses_tanggal`, `test_petugas_filter_akses_rahasia_diabaikan`, `test_pagination_dan_per_halaman`, `test_pagination_mempertahankan_filter`, `test_cari_karakter_khusus_aman` (`q` = `%_'\"`) , `test_htmx_mengembalikan_partial` (header `HX-Request: true` → tanpa `<html`), `test_tombol_tambah_hanya_admin_petugas`, `test_query_count_daftar` (`django_assert_num_queries(10)` untuk 1 request admin terautentikasi).
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_akses.py tests/arsip/test_daftar.py -q`.
- [ ] **Step 3: Implementasi** `akses.py`, `FilterSuratForm`, view `daftar`, template & partial. Untuk pencarian `cari(q)`: `qs.filter(Q(nomor_surat__icontains=q) | Q(perihal__icontains=q) | Q(pengirim__icontains=q) | Q(lokasi_fisik__icontains=q))` (Django meng-escape wildcard LIKE).
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: rbac visibility, archive list with search, filters, pagination"`.

---

### Task 6: Detail Surat, unduh/pratinjau lampiran, soft delete & Kotak Sampah

**Files:**
- Create: `apps/arsip/views/surat.py` tambah `detail`, `unduh`, `pratinjau`, `hapus`; `apps/arsip/views/sampah.py`; `templates/arsip/surat_detail.html`, `templates/arsip/sampah.html`
- Modify: `apps/arsip/urls.py`
- Test: `tests/arsip/test_detail.py`, `tests/arsip/test_berkas.py`, `tests/arsip/test_sampah.py`

**Interfaces:**
- `detail(request, pk)` (`/surat/<pk>/`, login): ambil dari `Surat.objects.select_related('kategori','created_by','updated_by').prefetch_related('lampiran')`; bila `not boleh_lihat_surat` → 404; bila `tingkat_akses == SANGAT_RAHASIA` → `log_dari_request(..., BUKA_RAHASIA, objek_tipe='surat', objek_id=str(pk), objek_label=nomor, ringkasan='Membuka detail surat Sangat Rahasia')`. Konteks `surat`, `lampiran_list`, `boleh_ubah` (`boleh_ubah_surat`). Template desain `w_06`.
- `unduh(request, pk)` (`/lampiran/<pk>/unduh/`, login): `Lampiran.objects.select_related('surat')`; 404 bila bukan pemilik-izin; 409 `HttpResponse("Berkas masih dikarantina.", status=409)` bila `not boleh_diunduh`; 404 bila berkas fisik hilang; log `UNDUH_BERKAS` (ringkasan `f"{ekstensi.upper()} • Status: {label_status}"` + `" • Akses Sangat Rahasia"` bila rahasia); `FileResponse(open(path,'rb'), as_attachment=True, filename=nama_asli, content_type='application/octet-stream')` + `X-Content-Type-Options: nosniff`, `Content-Length`.
- `pratinjau(request, pk)` (`/lampiran/<pk>/pratinjau/`, login): cek izin/status sama; tipe inline hanya `{'pdf':'application/pdf','jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png','webp':'image/webp','gif':'image/gif'}`; di luar itu → 415 `HttpResponse("Pratinjau tidak tersedia untuk tipe berkas ini.", status=415)`; dukung `Range: bytes=start-end` tunggal → 206 dengan `Content-Range: bytes s-e/total`, `Accept-Ranges: bytes`, `Content-Length`; range tidak valid → 416; `Content-Disposition: inline; filename="..."`; `X-Content-Type-Options: nosniff`; log `BUKA_RAHASIA` bila surat rahasia (ringkasan `'Membuka pratinjau surat Sangat Rahasia'`).
- `hapus(request, pk)` (`POST /surat/<pk>/hapus/`, admin): `get_object_or_404(Surat, pk=pk)`; `surat.hapus_lunak(request.user)`; `log_dari_request(SOFT_DELETE, objek_tipe='surat', objek_id=str(pk), objek_label=nomor, ringkasan='Dipindahkan ke Kotak Sampah')`; `messages.success("Surat dipindahkan ke Kotak Sampah.")`; redirect `arsip:daftar`.
- `sampah(request)` (`GET /sampah/`, admin): `Surat.all_objects.filter(deleted_at__isnull=False).select_related('deleted_by').order_by('-deleted_at')`, pagination `per` 10/25/50 (default 10), konteks `page_obj`, `total`, `querystring`, `mulai`, `akhir`.
- `pulihkan(request, pk)` (`POST /sampah/<pk>/pulihkan/`, admin): `get_object_or_404(Surat.all_objects, pk=pk, deleted_at__isnull=False)`; `surat.pulihkan()`; log `PULIHKAN_SURAT` ringkasan `"Dipulihkan dari Kotak Sampah"`; `messages.success("Surat berhasil dipulihkan.")`; redirect `arsip:sampah`.
- Template detail `surat_detail.html` (desain `w_06`): tautan "← Kembali ke Arsip Surat"; h1 `{nomor} — {perihal}` + badge akses; tombol Edit (`arsip:ubah`, admin) dan Hapus (Soft Delete) (admin, tombol membuka modal konfirmasi Alpine → form POST `arsip:hapus`); grid 12: kiri `lg:col-span-7` panel pratinjau (Alpine `x-data="{aktif: <pk lampiran pertama atau null>}"`): tab nama berkas di header, toolbar tombol "Unduh Berkas" (tautan `arsip:unduh`), area konten: PDF → `<iframe src="{% url 'arsip:pratinjau' l.pk %}" class="w-full h-[560px] bg-white" title="{{ l.nama_asli }}">`; gambar → `<img src="{% url 'arsip:pratinjau' l.pk %}" class="max-h-[560px] mx-auto" alt="{{ l.nama_asli }}">`; selain itu / belum bersih → kartu placeholder ikon + pesan ("Berkas masih dalam karantina..." / "Pratinjau tidak tersedia untuk tipe berkas ini. Silakan unduh berkas.") + tombol unduh bila bersih; kanan `lg:col-span-5`: kartu "Metadata Surat" (Nomor Surat mono, Kategori, Pengirim, Sumber `label_sumber`, Tanggal Surat, Tanggal Diterima, Lokasi Arsip Fisik, Deskripsi bila ada), kartu "Informasi Audit" (Dicatat Oleh `{nama} ({peran})`, Waktu Buat `tgl_waktu`, Terakhir Diubah `tgl_waktu`), kartu "Daftar Lampiran" (ikon file-text/file-archive, nama, `ukuran_berkas`, badge status via `label_status`; tombol "Unduh" bila boleh diunduh / teks "Karantina" bila belum).
- Template sampah `sampah.html` (desain `w_07`): heading "Kotak Sampah" (judul halaman "Kotak Sampah"), judul kartu "Kotak Sampah / Arsip Terhapus" + deskripsi dari desain; tabel: Nomor Surat, Perihal, Tingkat Akses, Dihapus Oleh, Waktu Hapus (`tgl_waktu`), Aksi (tombol Pulihkan → form POST `arsip:pulihkan` dengan konfirmasi); pagination; empty state "Kotak sampah kosong.".

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_detail.py`: `test_detail_admin_petugas_pimpinan_pengguna_sesuai_akses` (rahasia → 404 untuk petugas & pengguna; internal → 404 pengguna), `test_detail_menampilkan_metadata_dan_lampiran`, `test_detail_tombol_edit_hapus_hanya_admin`, `test_detail_rahasia_menulis_log_buka_rahasia`, `test_detail_surat_terhapus_404`. `tests/arsip/test_berkas.py`: `test_unduh_hanya_status_bersih` (menunggu/memindai/ditolak → 409; bersih → 200 attachment + nosniff), `test_unduh_izin_peran` (pengguna tak bisa unduh lampiran internal/rahasia → 404), `test_unduh_log_dan_ringkasan_rahasia`, `test_unduh_surat_terhapus_404`, `test_unduh_content_disposition_aman` (nama `../../evil nama.pdf` → filename aman tanpa path), `test_pratinjau_pdf_dan_gambar_inline`, `test_pratinjau_tipe_lain_415`, `test_pratinjau_range_206_dan_416`, `test_pratinjau_rahasia_log`. `tests/arsip/test_sampah.py`: `test_hapus_hanya_admin_dan_post`, `test_hapus_menyembunyikan_dari_daftar_detail_unduh`, `test_sampah_dan_pulihkan_admin`, `test_pulihkan_bukan_admin_403`, `test_log_soft_delete_dan_pulihkan`, `test_sampah_pagination`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_detail.py tests/arsip/test_berkas.py tests/arsip/test_sampah.py -q`.
- [ ] **Step 3: Implementasi** view, template, url.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: letter detail, secure attachment download/preview, soft delete and trash"`.

---

### Task 7: Layanan unggah chunked, karantina, pemindai ClamAV, worker, dan API unggah

**Files:**
- Create: `apps/arsip/services/unggahan.py`, `apps/arsip/services/scan.py`, `apps/arsip/views/unggahan.py`, `apps/arsip/management/commands/scan_worker.py`, `apps/arsip/management/commands/bersihkan_unggahan.py`
- Modify: `apps/arsip/urls.py`
- Test: `tests/arsip/test_unggahan_service.py`, `tests/arsip/test_unggahan_api.py`, `tests/arsip/test_scan.py`

**Interfaces:**
- `arsip.services.unggahan`: `class ValidasiUnggahan(Exception)`; `nama_aman(nama_asli: str) -> str` (basename untuk `/` dan `\`, buang karakter kontrol, NFKC, maks 180 karakter dengan ekstensi dipertahankan, fallback `"berkas"`); `mulai_unggahan(user, nama_asli: str, ukuran: int, surat: Surat|None = None) -> UnggahanSementara` (validasi ekstensi whitelist → pesan `"Format berkas tidak diizinkan."`; `ukuran > 0`; `ukuran <= LAMPIRAN_MAKS_TOTAL_BYTES`; `total_terpakai(user, surat) + ukuran <= LAMPIRAN_MAKS_TOTAL_BYTES` → `"Total lampiran melebihi batas 1 GB per surat."`; buat baris status `mengunggah`, `file.name = f"staging/{id}"`, `kedaluwarsa_pada = now + 24 jam`); `total_terpakai(user, surat=None) -> int` (jumlah `ukuran_diklaim` staging milik user berstatus selain `ditolak` dan belum kedaluwarsa + jumlah `ukuran` lampiran surat bila `surat` diberikan); `simpan_potongan(unggahan, offset: int, data: bytes) -> int` (atomik + `select_for_update`; tolak bila status bukan `mengunggah`, kedaluwarsa, `offset != ukuran_diterima`, data kosong, `len(data) > UPLOAD_CHUNK_MAX_BYTES`, atau total melebihi `ukuran_diklaim`; append ke berkas di `PRIVATE_STORAGE_ROOT/staging/<id>`; kembalikan `ukuran_diterima` baru); `selesaikan_unggahan(unggahan) -> UnggahanSementara` (wajib `ukuran_diterima == ukuran_diklaim`; hitung sha256 streaming; `validasi_isi_berkas(path, ekstensi) -> str|None` — pdf wajib diawali `%PDF-`, zip/docx/xlsx/pptx/odt/ods/odp wajib zip valid + deteksi enkripsi `flag_bits & 0x1` → `"Berpassword"`, zip rusak → `"Arsip rusak"`, rar wajib diawali `Rar!\x1a\x07` + `rarfile.RarFile(path).needs_password()` → `"Berpassword"`, rar rusak/error → `"Arsip RAR rusak"`, gambar diverifikasi Pillow → `"Berkas gambar tidak valid."`; bila alasan ada → status `ditolak`, `alasan_ditolak=alasan`, hapus berkas, log `TOLAK_BERKAS`; bila valid → status `menunggu`, simpan, lalu bila `settings.SCAN_INLINE` panggil `scan_objek(unggahan)`); `batalkan_unggahan(unggahan) -> None` (hapus berkas + baris); `konversi_ke_lampiran(unggahan, surat, user) -> Lampiran` (hanya status `menunggu|memindai|bersih`; pindahkan berkas ke `lampiran/<uuid4hex>.<ext>`, buat `Lampiran` dengan status/alasan/sha256/scan_berikutnya disalin, hapus baris staging tanpa menghapus berkas); `bersihkan_kedaluwarsa() -> int`.
- `arsip.services.scan`: `class PemindaiTidakTersedia(Exception)`, `class GalatPermanenPemindaian(Exception)`, `class Terinfeksi(Exception)` (atribut `signature`); `pindai_berkas(path: str) -> None` (backend `settings.SCAN_BACKEND`: `dev-noop` → `ImproperlyConfigured` bila `not settings.DEBUG`; `clamd` → TCP INSTREAM `zINSTREAM\0` + potongan 64 KiB berawalan panjang big-endian + `\0\0\0\0`, respons `stream: OK` bersih / `... FOUND` → `Terinfeksi(sig)` / `... ERROR` → `GalatPermanenPemindaian` / error socket-timeout → `PemindaiTidakTersedia`; `clamscan` → subprocess `[CLAMSCAN_BIN,'--no-summary','--stdout',path]`, rc 0 bersih, rc 1 `Terinfeksi`, batas ukuran/berkas tak terbaca → `GalatPermanenPemindaian`, binary hilang/timeout → `PemindaiTidakTersedia`; `none` → `PemindaiTidakTersedia`); `scan_objek(obj) -> None` (set `memindai`; sukses → `bersih`, `scan_selesai_at=now`, `scan_percobaan=0`; `Terinfeksi` → `ditolak` alasan `"Terdeteksi virus: <sig>"`; `GalatPermanenPemindaian` → `ditolak` alasan `"Tidak dapat diperiksa lengkap: <msg>"`; kedua penolakan menghapus berkas + log `TOLAK_BERKAS`; `PemindaiTidakTersedia` → kembali `menunggu`, `scan_percobaan += 1`, `scan_berikutnya_pada = now + min(2**percobaan, 300) detik`); `proses_antrean_scan(batas: int = 10) -> int` (kedua model, status `menunggu`, `scan_berikutnya_pada` null atau ≤ now, urut terlama; satu objek error tak terduga tidak menghentikan objek lain); `status_pemindai() -> dict` (`{"backend","tersedia","mode","pesan"}`; clamd dicek dengan `socket.create_connection(..., timeout=1)`).
- `scan_worker` command: `--sekali` (satu putaran lalu keluar), `--interval` (default 2 detik); loop `proses_antrean_scan()` tidur `interval`; keluar rapi saat SIGTERM/KeyboardInterrupt. `bersihkan_unggahan` command memanggil `bersihkan_kedaluwarsa()` dan mencetak jumlah.
- API JSON (`apps/arsip/views/unggahan.py`, semua `@login_required`): `POST /unggahan/mulai/` body JSON `{"nama","ukuran"}` → 201 `{"id","status":"mengunggah","chunk_max"}` / 400 `{"error"}`; `POST /unggahan/<uuid:pk>/potongan/?offset=N` body biner → 200 `{"diterima": int}` / 400 `{"error"}`; `POST /unggahan/<uuid:pk>/selesai/` → 200 `{"id","nama","ukuran","status","alasan"}`; `GET /unggahan/<uuid:pk>/status/` → 200 objek sama; `POST /unggahan/<uuid:pk>/batal/` → 204. Objek milik pengguna lain → 404. `GET` pada endpoint POST → 405.
- Nama URL (`arsip`): `unggahan_mulai`, `unggahan_potongan`, `unggahan_selesai`, `unggahan_status`, `unggahan_batal`.

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_unggahan_service.py`: `test_mulai_validasi_ekstensi_dan_ukuran`, `test_nama_berkas_traversal_dinormalkan` (`"../../evil.pdf"` → `"evil.pdf"`, `"a\\b\\c.docx"` → `"c.docx"`), `test_potongan_urutan_dan_offset` (`offset` salah → `ValidasiUnggahan`), `test_potongan_melebihi_klaim_ditolak`, `test_potongan_terlalu_besar_ditolak`, `test_selesai_sha256_dan_bersih_inline_dev_noop`, `test_zip_berpassword_ditolak` (zip valid dengan `ZipInfo.flag_bits |= 1` via mock `infolist`), `test_zip_rusak_ditolak`, `test_rar_berpassword_ditolak` (mock `rarfile.RarFile.needs_password -> True`), `test_rar_rusak_ditolak`, `test_pdf_palsu_ditolak`, `test_kuota_dihitung_dari_staging_dan_lampiran_lama` + `test_kuota_toleransi_tepat_1gb_dan_lebih_1_byte_ditolak` (override `LAMPIRAN_MAKS_TOTAL_BYTES=10` dsb.), `test_kuota_ditolak_tidak_dihitung`, `test_konversi_ke_lampiran_memindahkan_berkas`, `test_bersihkan_kedaluwarsa`. `tests/arsip/test_unggahan_api.py`: `test_flow_lengkap_mulai_potongan_selesai_status` (admin; dev-noop → `bersih`), `test_potongan_pengguna_lain_404`, `test_unggahan_kedaluwarsa_ditolak`, `test_get_potongan_405`, `test_tanpa_login_redirect`, `test_status_pemilik_saja`. `tests/arsip/test_scan.py`: server TCP palsu di thread untuk clamd: `test_clamd_bersih`, `test_clamd_terinfeksi_ditolak_berkas_dihapus_dan_log`, `test_clamd_mati_tetap_menunggu_dan_backoff`, `test_clamd_error_permanen_ditolak`, `test_dev_noop_ditolak_bila_debug_false`, `test_proses_antrean_menghormati_backoff`, `test_worker_lanjut_setelah_galat` (mock `pindai_berkas` raise RuntimeError untuk satu objek), `test_status_pemindai_clamd_mati`, `test_bersihkan_unggahan_command`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_unggahan_service.py tests/arsip/test_unggahan_api.py tests/arsip/test_scan.py -q`.
- [ ] **Step 3: Implementasi** modul, view, URL, command sesuai Interfaces.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: chunked upload staging, quarantine scan pipeline, clamav backends, worker"`.

---

### Task 8: Form Tambah/Ubah Surat + uploader Alpine + hapus lampiran

**Files:**
- Create: `templates/arsip/surat_form.html`, `static/js/upload.js`
- Modify: `apps/arsip/forms.py` (`SuratForm`), `apps/arsip/views/surat.py` (`tambah`, `ubah`, `hapus_lampiran`), `apps/arsip/urls.py`, `static/js/app.js` (tidak perlu bila `upload.js` mendaftar sendiri ke `alpine:init`), `templates/base.html` (muat `upload.js` hanya di halaman form via `{% block skrip %}`)
- Test: `tests/arsip/test_surat_form.py`

**Interfaces:**
- `arsip.forms.SuratForm(ModelForm)` model `Surat`, field `['nomor_surat','kategori','perihal','pengirim','tanggal_surat','tanggal_diterima','sumber','tingkat_akses','lokasi_fisik','deskripsi']`; `__init__(user)` membatasi pilihan `tingkat_akses` (Petugas: Umum/Internal saja; Admin: semua) dan `kategori` urut nama; widget dengan kelas desain (`input`, `select`); `clean_tingkat_akses` menolak Sangat Rahasia untuk non-admin dengan pesan `"Petugas tidak dapat mengarsipkan surat Sangat Rahasia."`; label Indonesia sesuai desain (`Nomor Surat`, `Kategori`, `Perihal`, `Pengirim`, `Tanggal Surat`, `Tanggal Diterima`, `Sumber Penerimaan`, `Tingkat Akses`, `Lokasi Arsip Fisik`, `Deskripsi / Catatan`).
- `tambah(request)` (`GET/POST /surat/tambah/`, `@peran_wajib(Role.ADMIN, Role.PETUGAS)`): GET form kosong (initial tanggal hari ini WIT); POST: validasi form + `unggahan_ids = request.POST.getlist('unggahan_ids')`: bila ada id yang bukan milik user/format salah/status `mengunggah` → tambahkan error non-field; baris `ditolak` diabaikan; `total = sum(ukuran_diklaim accepted)` harus ≤ `LAMPIRAN_MAKS_TOTAL_BYTES` → error non-field `"Total lampiran melebihi batas 1 GB per surat."`; bila valid: atomik buat `Surat` (`created_by=updated_by=user`), `konversi_ke_lampiran` untuk tiap accepted (urut `dibuat_pada`), log `TAMBAH_SURAT` (objek_tipe `'surat'`, objek_id `str(surat.pk)`, objek_label `nomor_surat`, ringkasan `f"Sumber: {label_sumber} • Akses: {label_akses}"`) dan `UNGGAH_LAMPIRAN` per lampiran (ringkasan `f"{ukuran_berkas} {ext.upper()} • Status: {label_status}"`), `messages.success("Surat berhasil disimpan.")`, redirect `arsip:detail`.
- `ubah(request, pk)` (`GET/POST /surat/<pk>/ubah/`, hanya Admin): `get_object_or_404(Surat, pk=pk)`; GET form instance + `lampiran_list`; POST sama seperti tambah tetapi `total = sum(lampiran lama) + sum(staging accepted)` ≤ batas; `updated_by = request.user`; log `UBAH_SURAT`; redirect detail. Staging yang sudah dikonversi milik surat ini tidak dihitung dua kali (hanya `unggahan_ids` baru).
- `hapus_lampiran(request, pk)` (`POST /lampiran/<pk>/hapus/`, hanya Admin): `get_object_or_404(Lampiran.objects.select_related('surat'), pk=pk)`; hapus berkas fisik (`storage.delete`), log `HAPUS_LAMPIRAN` (objek_label `surat.nomor_surat`, ringkasan `f"{nama_asli} dihapus"`), hapus baris, `messages.success("Lampiran dihapus.")`, redirect `arsip:ubah` surat.
- `surat_form.html` (desain `w_05`): root form `x-data='unggahanApp({...})'` dengan konfigurasi via `{{ config_unggah|json_script:"unggahan-config" }}`; 3 kartu bagian sesuai desain; pilihan `sumber` dan `tingkat_akses` sebagai pill radio `peer` (ikon Lucide mail/message-circle/scan-line; warna rahasia merah); bagian lampiran: teks `Total Ukuran: <span x-text="ringkasanTotal"></span> / 1 GB`, progress bar `:style="'width:' + persenTotal + '%'"`, dropzone (`@dragover.prevent`, `@drop.prevent="jatuhkan($event)"`, klik memicu `<input type="file" multiple class="sr-only" x-ref="input" @change="pilihBerkas($event)">`), daftar baris staging (`<template x-for="item in files" :key="item.kunci">`) dengan ikon file/arsip, nama, ukuran, badge status (`Bersih` success, `Memindai... <persen>%` warning, `Karantina` warning, `Ditolak: <alasan>` error), tombol hapus (`batal(item)`); `<template x-for>` hidden input `name="unggahan_ids" :value="item.id"` hanya bila `terima(item)`; daftar lampiran lama (mode ubah) dengan tombol Hapus (form POST terpisah `arsip:hapus_lampiran` + konfirmasi); error field & non-field; footer sticky: `Batal` (tautan kembali) + tombol submit `Simpan Surat & Lampiran`.
- `static/js/upload.js`: mendaftarkan `Alpine.data('unggahanApp', (config) => ({...}))` lewat listener `alpine:init`; state: `files: []`, `urutan: 0`; getter `terima(item)` (`['menunggu','memindai','bersih'].includes(item.status)`), `totalDiterima`, `persenTotal` (0–100, 1 desimal); methods: `tambahBerkas(daftar)` (cek ekstensi terhadap `config.ekstensi`, ukuran > 0, total diterima + file baru ≤ `config.maksTotal`; item baru `{kunci, id:null, nama, ukuran, status:'mengunggah', alasan:'', progres:0, persen:0, xhr:null}` lalu `unggah(item)`), `unggah(item)` async: POST `config.mulaiUrl` JSON {nama, ukuran} (header `X-CSRFToken`) → `item.id`; loop `offset` kelipatan `config.chunkMax` hingga selesai; tiap potongan `fetch(config.potonganUrl.replace('__ID__', item.id) + '?offset=' + offset, {method:'POST', headers:{'X-CSRFToken':config.csrf, 'Content-Type':'application/octet-stream'}, body: file.slice(offset, offset+config.chunkMax)})`; update `item.progres`/`persen`; setelah semua: POST `config.selesaiUrl` → set `status`/`alasan`; bila `menunggu|memindai` jadwalkan `poll(item, 0)`; error jaringan/HTTP → `status='ditolak'`, `alasan=pesan`; `poll(item, n)` GET status tiap 2000 ms maks 30 kali (berhenti bila `bersih/ditolak`; setelah batas tampilkan status `menunggu` "Menunggu pemindai — dikarantina"); `batal(item)` POST `config.batalUrl` bila `item.id` lalu hapus dari daftar; `jatuhkan(event)`/`pilihBerkas(event)` memanggil `tambahBerkas`.
- Konteks view `config_unggah`: `{"mulaiUrl": reverse('arsip:unggahan_mulai'), "potonganUrl": reverse('arsip:unggahan_potongan', args=['00000000-0000-0000-0000-000000000000']).replace('00000000-0000-0000-0000-000000000000','__ID__'), "selesaiUrl": ..., "statusUrl": ..., "batalUrl": ..., "csrf": get_token(request), "maksTotal": settings.LAMPIRAN_MAKS_TOTAL_BYTES, "chunkMax": 4*1024*1024, "ekstensi": sorted(EKSTENSI_DIIZINKAN)}` (URL selesai/status/batal memakai placeholder `__ID__`).

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_surat_form.py`: `test_form_tambah_tampil_untuk_admin_petugas_403_untuk_lain`, `test_tambah_surat_admin_sukses_dan_log`, `test_petugas_tambah_umum_internal_sukses`, `test_petugas_tidak_bisa_sangat_rahasia` (tidak tersimpan + error), `test_pilihan_akses_petugas_tanpa_rahasia_di_html`, `test_simpan_dengan_unggahan_bersih_konversi_dan_file_pindah`, `test_simpan_mengabaikan_unggahan_ditolak`, `test_unggahan_ids_milik_pengguna_lain_ditolak`, `test_melebihi_kuota_ditolak` (override batas kecil), `test_ubah_hanya_admin_petugas_403`, `test_ubah_surat_dan_tambah_lampiran_baru`, `test_tambah_lampiran_edit_melebihi_kuota_ditolak`, `test_hapus_lampiran_admin_file_terhapus_dan_log`, `test_hapus_lampiran_non_admin_403`, `test_template_memuat_config_unggah_dan_json_script`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_surat_form.py -q`.
- [ ] **Step 3: Implementasi** form, view, template, URL, JS; jalankan `npm run build:css` bila ada kelas Tailwind baru.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: letter create/edit form with chunked uploader UI and attachment delete"`.

---

### Task 9: Dashboard dengan statistik terfilter izin dan grafik

**Files:**
- Create: `apps/arsip/services/dashboard.py`, `apps/arsip/views/dashboard.py`, `templates/arsip/dashboard.html`
- Modify: `apps/arsip/urls.py`
- Test: `tests/arsip/test_dashboard.py`

**Interfaces:**
- `arsip.services.dashboard.rentang_default() -> tuple[date, date]` (`date(today.year,1,1)` s.d. `today` waktu WIT).
- `statistik_dashboard(user, dari: date, sampai: date) -> dict` dengan kunci: `total: int`; `sumber: list[dict]` — selalu 3 item urut Email/WhatsApp/Scan-Dokumen, tiap `{"kode","label","jumlah","persen"}` (persen float 0–100, 0 bila total 0); `bulanan: list[dict]` — bulan dari `min(dari, awal bulan sampai-11 bulan)` s.d. bulan `sampai`, tiap `{"kunci":"YYYY-MM","label":"Jul","masuk":int,"terverifikasi":int}`; `kategori: list[dict]` urut jumlah desc lalu nama, tiap `{"nama","jumlah","persen_bar"}` (`persen_bar` relatif terhadap jumlah maksimum, 0 bila kosong); `donat: list[dict]` 3 segmen sumber `{"label","persen","warna"}` warna `primary|accent|info`; `terbaru: list[Surat]` maks 5 urut `-tanggal_diterima, -id`. Semua dari `surat_terlihat_qs(user)` difilter `tanggal_diterima__range=(dari, sampai)`. `terverifikasi` = surat dengan ≥1 lampiran dan **semua** lampirannya berstatus `bersih`.
- View `dashboard` (`GET /dashboard/`, login): `user.is_pengguna` → redirect `arsip:daftar`; baca `dari`/`sampai` (ISO `YYYY-MM-DD`; tidak valid/kosong → default; bila `dari > sampai` tukar); konteks `stats`, `dari`, `sampai`, `form_periode`; `log_terbaru` = 5 `ActivityLog` terbaru hanya bila admin.
- Template `dashboard.html` (desain `w_03`): judul halaman "Dashboard Overview"; strip filter "Periode Laporan:" input date `dari`/`sampai` + tombol "Terapkan Filter" (GET) + tautan Reset; 4 KPI card (Total Surat, Sumber Email, Sumber WhatsApp, Sumber Scan/Dokumen + persen `persen`); kartu "Tren Arsip Bulanan" (bar berpasangan primary = Surat Masuk, accent = Terverifikasi, tinggi relatif terhadap nilai maksimum seri, label bulan, legenda, tooltip `title` berisi angka; bila kosong empty state); kartu "Jumlah per Kategori" (bar horizontal `persen_lebar`, nama + jumlah); kartu "Sumber Penerimaan" (donut CSS `conic-gradient` dari `donat`, pusat total, legenda persen); kartu "Surat Terbaru" (tabel Nomor, Perihal, Akses badge, tanggal; tautan detail; "Lihat Semua Arsip →"); kartu "Log Aktivitas Terbaru" hanya admin (5 baris: `tgl_waktu_detik`, "{nama} ({peran}) {ringkasan}" + badge jenis, tombol "Buka Log Lengkap →" ke `arsip:log`).

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_dashboard.py`: service: `test_statistik_hanya_surat_terlihat_per_peran` (petugas tanpa rahasia; pimpinan termasuk; pengguna hanya umum), `test_statistik_filter_tanggal_diterima`, `test_sumber_selalu_tiga_dan_persen`, `test_bulanan_series_dan_terverifikasi` (bersih semua → terverifikasi; ada menunggu/ditolak → tidak; tanpa lampiran → tidak), `test_bulanan_maks_12_bulan_terakhir`, `test_kategori_urut_dan_persen_bar`, `test_terbaru_lima`, `test_data_kosong_tidak_error`; view: `test_dashboard_admin_petugas_pimpinan_200`, `test_dashboard_pengguna_redirect_ke_arsip`, `test_dashboard_filter_tanggal_get`, `test_dashboard_tanggal_tidak_valid_pakai_default`, `test_dashboard_log_preview_hanya_admin`, `test_dashboard_query_count` (≤ 12), `test_dashboard_menampilkan_grafik_dan_label_bulan`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_dashboard.py -q`.
- [ ] **Step 3: Implementasi** service + view + template + URL.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: role-scoped dashboard with date filter and css charts"`.

---

### Task 10: Manajemen Kategori

**Files:**
- Create: `apps/arsip/views/kategori.py`, `templates/arsip/kategori_daftar.html`, `templates/arsip/kategori_form.html`
- Modify: `apps/arsip/forms.py` (`KategoriForm`), `apps/arsip/urls.py`
- Test: `tests/arsip/test_kategori.py`

**Interfaces:**
- `arsip.forms.KategoriForm(ModelForm)` field `['nama','deskripsi']`; `nama` wajib unik (validasi model), label `Nama Kategori`, `Deskripsi`.
- `kategori_daftar` (`GET /kategori/`, admin): daftar `Kategori.objects.annotate(jumlah_surat=Count('surat', filter=Q(surat__deleted_at__isnull=True))).order_by('nama')`; filter `q` (nama/deskripsi icontains); pagination 20; konteks `page_obj`, `total`, `q`.
- `kategori_tambah` (`GET/POST /kategori/tambah/`, admin): form; sukses → log `TAMBAH_KATEGORI` (`objek_tipe='kategori'`, `objek_id=str(pk)`, `objek_label=nama`, ringkasan `'Kategori dibuat'`), `messages.success("Kategori berhasil ditambahkan.")`, redirect `arsip:kategori_daftar`.
- `kategori_ubah` (`GET/POST /kategori/<pk>/ubah/`, admin): log `UBAH_KATEGORI` ringkasan `'Kategori diperbarui'`; redirect daftar.
- `kategori_hapus` (`POST /kategori/<pk>/hapus/`, admin): bila `Surat.all_objects.filter(kategori=kategori).exists()` → `messages.error("Kategori tidak dapat dihapus karena masih dipakai oleh surat.")` tanpa menghapus; selain itu hapus + log `HAPUS_KATEGORI` + `messages.success("Kategori dihapus.")`; redirect daftar.
- Template `kategori_daftar.html` (desain `w_08`): judul "Manajemen Kategori" + deskripsi "Atur klasifikasi surat masuk untuk mempermudah pengelompokan dan pencarian arsip."; tombol "+ Tambah Kategori"; tabel Nama Kategori, Total Surat (`{jumlah} surat`), Deskripsi, Aksi (Ubah, Hapus dengan konfirmasi); empty state.
- Template `kategori_form.html`: kartu "Tambah / Ubah Kategori": Nama Kategori*, Deskripsi textarea, tombol Batal + "Simpan Kategori".
- URL (`arsip`): `kategori_daftar` `kategori/`, `kategori_tambah` `kategori/tambah/`, `kategori_ubah` `kategori/<int:pk>/ubah/`, `kategori_hapus` `kategori/<int:pk>/hapus/`.

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_kategori.py`: `test_kategori_hanya_admin` (petugas/pimpinan/pengguna → 403 untuk daftar/tambah/ubah/hapus), `test_tambah_kategori_dan_log`, `test_nama_kategori_unik_ditolak`, `test_ubah_kategori_dan_log`, `test_hapus_kategori_kosong_dan_log`, `test_hapus_ditolak_bila_dipakai_surat_aktif_atau_terhapus`, `test_total_surat_tidak_menghitung_terhapus`, `test_cari_kategori`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_kategori.py -q`.
- [ ] **Step 3: Implementasi** form, view, template, URL.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: category management"`.

---

### Task 11: Pengguna & Peran (tambah, ubah, reset sandi, aktif/nonaktif)

**Files:**
- Create: `templates/accounts/pengguna_daftar.html`, `templates/accounts/pengguna_form.html`
- Modify: `apps/accounts/forms.py` (`PenggunaTambahForm`, `PenggunaUbahForm`), `apps/accounts/views.py`, `apps/accounts/urls.py`
- Test: `tests/accounts/test_pengguna.py`

**Interfaces:**
- `PenggunaTambahForm(forms.ModelForm)`: field `nama_lengkap`, `username`, `email`, `role` (label "Peran"), `is_active` (label "Aktif"), `kata_sandi` (CharField min 8, widget password, label "Kata Sandi"); `save()` → `User.objects.create_user(username=..., email=..., password=kata_sandi, nama_lengkap=..., role=..., is_active=...)`. `PenggunaUbahForm`: field `nama_lengkap`, `username`, `email`, `role`, `is_active`; `clean()` menolak (a) menonaktifkan diri sendiri, (b) menurunkan peran diri sendiri dari admin, (c) menghilangkan Administrator aktif terakhir (`User.objects.filter(role=ADMIN, is_active=True).exclude(pk=self.instance.pk).exists()` false dan target admin aktif serta hasil baru bukan admin aktif) → pesan `"Harus ada minimal satu Administrator aktif."`.
- Views (semua `@peran_wajib(Role.ADMIN)`): `pengguna_daftar` (`GET /pengguna/`): filter GET `q` (nama_lengkap/username/email icontains), `peran` (valid role), `status` (`aktif|nonaktif`), order `role, nama_lengkap, username`, pagination 10/25/50 default 10. `pengguna_tambah` (`GET/POST /pengguna/tambah/`): simpan + log `TAMBAH_PENGGUNA` (objek_tipe `'pengguna'`, objek_id str(pk), objek_label `username`, ringkasan `f"Peran: {peran_label}"`), messages, redirect daftar. `pengguna_ubah` (`GET/POST /pengguna/<pk>/ubah/`): simpan (tanpa ubah sandi) + log `UBAH_PENGGUNA` (ringkasan ringkas perubahan peran/status), redirect daftar. `pengguna_reset` (`POST /pengguna/<pk>/reset/`): sandi acak `get_random_string(12)`, `set_password`, simpan, log `RESET_SANDI`, `messages.success(f"Kata sandi sementara untuk {u.nama_tampil}: {sandi} — catat sekarang, tidak ditampilkan lagi.")`, redirect daftar. `pengguna_toggle` (`POST /pengguna/<pk>/toggle/`): pakai aturan proteksi yang sama dengan `PenggunaUbahForm.clean`; balik `is_active`; log `UBAH_PENGGUNA`; redirect daftar.
- Template `pengguna_daftar.html` (desain `w_09`): judul "Pengguna & Peran" + deskripsi; tombol "+ Tambah Pengguna"; filter Pencarian, Semua Peran, Semua Status (auto-submit GET); tabel: Nama Lengkap, Username / Email, Peran (badge: Administrator primary, Petugas info, Pimpinan accent-container, Pengguna biasa surface-muted), Status (Aktif success / Nonaktif error), Login Terakhir (`tgl_waktu` atau "Belum pernah"), Aksi: "Edit" (tautan), tombol "Reset" (form POST konfirmasi `accounts:pengguna_reset`), tombol "Nonaktifkan"/"Aktifkan" (form POST konfirmasi `accounts:pengguna_toggle`); pagination.
- Template `pengguna_form.html`: kartu "Tambah Pengguna"/"Ubah Pengguna": field Nama Lengkap*, Username*, Email*, Peran*, Status (checkbox), Kata Sandi* (hanya tambah), Batal, "Simpan Pengguna".

- [ ] **Step 1: Test gagal dulu** — `tests/accounts/test_pengguna.py`: `test_hanya_admin_403_untuk_lain`, `test_daftar_filter_peran_status_dan_cari`, `test_tambah_pengguna_valid_dan_log_dan_bisa_login`, `test_tambah_username_atau_email_duplikat_ditolak`, `test_kata_sandi_kurang_8_ditolak`, `test_ubah_pengguna_dan_log`, `test_admin_tidak_bisa_nonaktifkan_diri`, `test_admin_tidak_bisa_turunkan_diri`, `test_admin_aktif_terakhir_dilindungi` (lewat ubah dan toggle), `test_admin_lain_masih_ada_boleh_diturunkan`, `test_reset_sandi_menghasilkan_sandi_berfungsi_dan_log`, `test_toggle_aktif_nonaktif_dan_log`, `test_daftar_pagination`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/accounts/test_pengguna.py -q`.
- [ ] **Step 3: Implementasi** form, view, URL, template.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: user and role management with last-admin protection"`.

---

### Task 12: Halaman Log Aktivitas (append-only, read-only)

**Files:**
- Create: `apps/arsip/views/log.py`, `templates/arsip/log.html`
- Modify: `apps/arsip/urls.py`
- Test: `tests/arsip/test_log_page.py`

**Interfaces:**
- View `log` (`GET /log/`, `@peran_wajib(Role.ADMIN)`): `ActivityLog.objects.select_related('user').order_by('-waktu')`; filter GET: `q` (icontains pada `objek_label`, `ringkasan`, `username_snapshot`, `nama_snapshot`), `jenis` (harus anggota `JenisAktivitas.values`), `pengguna` (id user valid → filter `user_id`), `dari`/`sampai` (date, batas hari WIT: `waktu__gte = make_aware(datetime(dari, 0, 0), WIT)` dan `waktu__lt = make_aware(datetime(sampai + 1 hari, 0, 0), WIT)`), `per` 25/50/100 default 25; pagination; konteks `page_obj`, `total`, `querystring`, `daftar_pengguna` (`User.objects.order_by('nama_lengkap')`), `pilihan_jenis` (`JenisAktivitas.choices`), filter values.
- Template `log.html` (desain `w_10`): judul "Log Aktivitas" + pill "Read-Only / Append-Only Audit Trail"; strip filter: Pencarian, Semua Aktivitas (`jenis`), Semua Pengguna (`pengguna`), dari, sampai, Reset; tabel: Timestamp (`tgl_waktu_detik` mono), Pengguna (`nama_snapshot` atau "—" bila null), Peran (`peran_snapshot`), Jenis Aktivitas (badge mono: prefix `UNDUH`/`BUKA` → info, `HAPUS`/`SOFT_DELETE`/`TOLAK`/`LOGIN_GAGAL` → error, `PULIHKAN`/`LOGIN_SUKSES`/`LOGIN_GOOGLE` → success, lainnya warning/netral), Objek Target (`objek_label` mono; fallback `objek_tipe#objek_id`), Ringkasan Metadata; tanpa tombol aksi apa pun; pagination; empty state "Belum ada aktivitas yang tercatat.".

- [ ] **Step 1: Test gagal dulu** — `tests/arsip/test_log_page.py`: `test_log_hanya_admin` (lain → 403), `test_log_menampilkan_kolom_dan_data`, `test_filter_jenis_pengguna_tanggal_dan_cari`, `test_filter_tanggal_memakai_batas_hari_wit` (log 23:30 WIT tanggal 20 ikut `sampai=20`), `test_pagination_dan_per`, `test_halaman_tidak_memuat_form_post_ubah_hapus`, `test_log_query_count` (≤ 6 untuk 25 baris + daftar pengguna).
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/arsip/test_log_page.py -q`.
- [ ] **Step 3: Implementasi** view, template, URL.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: read-only append-only activity log page"`.

---

### Task 13: Pengaturan & Branding + login Google toggle + kesehatan sistem

**Files:**
- Create: `apps/core/forms.py`, `apps/arsip/views/pengaturan.py`, `templates/arsip/pengaturan.html`
- Modify: `apps/core/models.py` (properti `logo_vertikal_url`, `logo_horizontal_url`), `apps/core/views.py` (+`branding_logo`), `config/urls.py`, `apps/arsip/urls.py`, `templates/accounts/login.html` & `templates/partials/_sidebar.html` (pakai properti URL logo), `apps/arsip/views/pengaturan.py`
- Test: `tests/core/test_pengaturan_views.py`

**Interfaces:**
- `Pengaturan.logo_vertikal_url -> str|None` / `logo_horizontal_url -> str|None`: bila field terisi & berkas ada → `reverse('branding_logo', args=['vertikal'|'horizontal']) + f'?v={int(updated_at.timestamp())}'`, else `None`.
- `core.views.branding_logo(request, jenis)` (`GET /branding/<jenis>/`, publik): `jenis` `vertikal|horizontal`; ambil field logo; 404 bila kosong/berkas tidak ada; `FileResponse(open(path,'rb'), content_type=<dari ekstensi>)` + `Cache-Control: public, max-age=300`.
- `core.forms.PengaturanBrandingForm(ModelForm)` model `Pengaturan` field `['nama_aplikasi','logo_vertikal','logo_horizontal','warna_primary','warna_accent','warna_surface']`; widget `type=color` untuk 3 warna; `clean_logo_vertikal`/`clean_logo_horizontal`: ukuran > 2 MiB → `"Ukuran logo maksimal 2 MB."`; ekstensi/format gambar divalidasi ImageField (Pillow); `clean_nama_aplikasi`: strip, wajib. `core.forms.PengaturanGoogleForm(forms.Form)`: `google_login_aktif = BooleanField(required=False)`.
- View `pengaturan` (`GET/POST /pengaturan/`, `@peran_wajib(Role.ADMIN)`): POST `bagian=branding` → form branding dengan `instance=Pengaturan.load()`, `request.FILES`; valid → `obj = form.save(commit=False); obj.pk=1; obj.updated_by=request.user; obj.save()`; log `UBAH_BRANDING` ringkasan `'Branding diperbarui'`; `messages.success("Branding berhasil disimpan.")`; POST `bagian=google` → bila `google_login_aktif` true dan `not (settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)` → tambahkan error form `"Kredensial Google (GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET) belum diisi di .env."` (tidak menyimpan); selain itu simpan + log `UBAH_PENGATURAN` ringkasan `f"Masuk dengan Google: {'aktif' if ... else 'nonaktif'}"`; keduanya redirect `arsip:pengaturan`. Konteks GET: `branding_form`, `google_form` (initial dari pengaturan), `google_terkonfigurasi` (bool env), `google_redirect_uri` = `request.build_absolute_uri(reverse('accounts:google_callback'))`, `pemindai = status_pemindai()`, `disk` = `shutil.disk_usage(<folder yang ada dari PRIVATE_STORAGE_ROOT ke atas>)` → `{"total","terpakai","persen","teks"}` (`teks` = `f"{ukuran_berkas(terpakai)} / {ukuran_berkas(total)} ({persen}%)"`), `jumlah_karantina` = `Lampiran.objects.filter(status_scan__in=[MENUNGGU, MEMINDAI]).count()`, `jumlah_unggahan_karantina` = staging serupa.
- Template `pengaturan.html` (desain `w_11`): kartu "Branding & Identitas": Nama Aplikasi; dua kartu dashed "Logo Vertikal (Halaman Login)" & "Logo Horizontal (Header & Sidebar)" dengan pratinjau (logo unggahan via `logo_*_url` atau statis default) + input file "Ganti Logo Vertikal/Horizontal"; 3 kartu warna (Primary Navy, Hermon Gold, Surface White) berisi `<input type="color">` + input teks hex `#RRGGBB`; tombol "Simpan Branding". Kartu "Masuk dengan Google": checkbox + status kredensial ("Terkonfigurasi"/"Belum diatur di .env") + Redirect URI (`<code>` + tombol salin Alpine) + tombol "Simpan Pengaturan Google". Kartu "Kesehatan Sistem & Penyimpanan": "Kapasitas HDD Penyimpanan Arsip (Termasuk Karantina)" bar + teks; baris status pemindai (backend, tersedia/tidak, mode); jumlah lampiran karantina; kartu "Jadwal Pencadangan Mingguan (Read-Only)" dengan teks dari desain.

- [ ] **Step 1: Test gagal dulu** — `tests/core/test_pengaturan_views.py`: `test_pengaturan_hanya_admin_403_untuk_lain`, `test_halaman_menampilkan_form_dan_info_sistem`, `test_simpan_branding_nama_dan_warna_dan_log` (setelah POST, halaman berikut memuat `--c-primary: ...` sesuai warna baru), `test_simpan_logo_vertikal_valid_dan_branding_logo_menyajikan` (file tersimpan di BRANDING_STORAGE_ROOT, `/branding/vertikal/` 200 image, template login memuat URL tersebut), `test_logo_terlalu_besar_ditolak` (> 2 MiB), `test_logo_bukan_gambar_ditolak`, `test_branding_logo_404_bila_kosong_dan_akses_publik`, `test_google_toggle_on_tanpa_kredensial_error_dan_tetap_false`, `test_google_toggle_on_dengan_kredensial_tersimpan_dan_tombol_login_muncul` (override_settings GOOGLE_CLIENT_ID/SECRET), `test_google_toggle_off_dan_log`, `test_warna_hex_tidak_valid_ditolak`, `test_disk_dan_status_pemindai_tampil`, `test_redirect_uri_google_ditampilkan`.
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/core/test_pengaturan_views.py -q`.
- [ ] **Step 3: Implementasi** form, properti model, view logo, view pengaturan, template, URL; perbarui login/sidebar memakai `logo_*_url`; jalankan `npm run build:css` bila perlu.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: branding settings, google login toggle, system health panel"`.

---

### Task 14: Paket deploy CloudPanel, backup, seed demo, dan dokumentasi

**Files:**
- Create: `deploy/cloudpanel/{install.sh,.env.example,gunicorn.conf.py,simpan-surat.service.tpl,simpan-surat-worker.service.tpl,setup-systemd.sh,backup.sh,restore.sh,backup.env.example}`, `docs/DEPLOYMENT-CLOUDPANEL.md`, `docs/OPERATIONS.md`, `README.md`, `apps/arsip/management/commands/seed_demo.py`
- Modify: `.env.example` (samakan dengan daftar env)
- Test: `tests/core/test_prod_settings.py`, `tests/arsip/test_seed_demo.py`

**Interfaces:**
- `.env.example` (root & `deploy/cloudpanel/.env.example` sama): `DJANGO_SECRET_KEY=`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=arsip.example.ac.id`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://arsip.example.ac.id`, `DB_NAME=simpan_surat`, `DB_USER=simpan_surat`, `DB_PASSWORD=`, `DB_HOST=127.0.0.1`, `DB_PORT=3306`, `APP_PORT=8000`, `PRIVATE_STORAGE_ROOT=/home/<siteuser>/data/simpan-surat/private`, `BRANDING_STORAGE_ROOT=/home/<siteuser>/data/simpan-surat/branding`, `SCAN_BACKEND=clamd`, `SCAN_INLINE=0`, `CLAMD_HOST=127.0.0.1`, `CLAMD_PORT=3310`, `CLAMSCAN_BIN=clamscan`, `GOOGLE_CLIENT_ID=`, `GOOGLE_CLIENT_SECRET=`, `LAMPIRAN_MAKS_TOTAL_BYTES=1073741824`, `UPLOAD_CHUNK_MAX_BYTES=8388608`.
- `config/settings/prod.py`: raise `ImproperlyConfigured` bila `SCAN_BACKEND == 'dev-noop'`; `SECURE_SSL_REDIRECT=False` (CloudPanel Nginx yang redirect; Django di belakang proxy), `SECURE_PROXY_SSL_HEADER`, cookie secure, HSTS, dll seperti Task 1.
- `install.sh` (bash, dijalankan dari root proyek sebagai site user): `set -euo pipefail`; `python3 -m venv venv`; `venv/bin/pip install -U pip wheel`; `venv/bin/pip install -r requirements.txt`; `mkdir -p storage/private storage/branding`; bila `.env` belum ada salin dari `.env.example` lalu peringatkan untuk mengedit & keluar; muat `.env`; `venv/bin/python manage.py migrate --noinput`; `collectstatic --noinput`; `createcachetable`; bila `ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD` diset → `buat_admin`; `venv/bin/python manage.py check`; cetak langkah berikutnya (systemd, vhost, admin). Idempoten.
- `gunicorn.conf.py`: `bind = f"127.0.0.1:{os.environ.get('APP_PORT','8000')}"`, `workers = int(os.environ.get('GUNICORN_WORKERS','3'))`, `threads = int(os.environ.get('GUNICORN_THREADS','2'))`, `timeout = 120`, `graceful_timeout = 30`, `max_requests = 1000`, `max_requests_jitter = 100`, `forwarded_allow_ips = '127.0.0.1'`, `accesslog = '-'`, `errorlog = '-'`, `capture_output = True`.
- `simpan-surat.service.tpl`: `[Unit] Description=Simpan Surat Digital (Gunicorn) After=network.target mariadb.service mysql.service`; `[Service] Type=simple User=__SITE_USER__ Group=__SITE_USER__ WorkingDirectory=__APP_DIR__ EnvironmentFile=__APP_DIR__/.env ExecStart=__APP_DIR__/venv/bin/gunicorn -c __APP_DIR__/deploy/cloudpanel/gunicorn.conf.py config.wsgi:application Restart=always RestartSec=3 PrivateTmp=true NoNewPrivileges=true`; `[Install] WantedBy=multi-user.target`. Worker template serupa dengan `ExecStart=__APP_DIR__/venv/bin/python __APP_DIR__/manage.py scan_worker`.
- `setup-systemd.sh` (root, argumen `SITE_USER DOMAIN [APP_PORT]`): `APP_DIR=/home/$SITE_USER/htdocs/$DOMAIN`; ganti placeholder dengan `sed`; pasang ke `/etc/systemd/system/`; `daemon-reload`; `enable --now simpan-surat simpan-surat-worker`; tampilkan status; cetak pengingat vhost `client_max_body_size 20m;` dan `python manage.py buat_admin`.
- `backup.sh` (site user): `set -euo pipefail`; sumber `deploy/cloudpanel/backup.env` (`BACKUP_DIR` wajib, `BACKUP_KEEP` default 4, `BACKUP_GPG_RECIPIENT` opsional, `BACKUP_GPG_PASSPHRASE_FILE` opsional) & `.env` (kredensial DB, `PRIVATE_STORAGE_ROOT`); `mysqldump --single-transaction --quick --defaults-extra-file=<file sementara 600>` → `gzip`; `tar -czf` isi `storage/private` (dan `storage/branding`); bila GPG diset → `gpg --batch --yes --encrypt --recipient` atau `--symmetric --passphrase-file`; salin ke `BACKUP_DIR/simpan-surat-<YYYYMMDD-HHMM>/`; `chmod 700/600`; rotasi menyisakan `BACKUP_KEEP` terbaru; log ringkas. `restore.sh <dir-backup> --ya`: dekripsi bila perlu, `gunzip | mysql`, `tar -xzf -C $PRIVATE_STORAGE_ROOT`.
- `seed_demo` (hanya bila `settings.DEBUG` true; `--paksa` tidak ada): buat user demo (admin `m.wenda@stkip-hermon.ac.id`, petugas `s.rahmawati@...`, pimpinan `y.kogoya@...`, pengguna `y.rumbiak@...`, sandi semua `Demo12345!`, dicetak), 4 kategori, ±12 surat (nomor/perihal/pengirim dari desain: `114/LLDIKTI14/2026`, `048/YPK-HT/XII/2026`, `009/SENAT-RHS/2026`, `089/KIP-K/XII/2026`, `021/PEMKAB-MMK/XII/2026`, `302/LPPM-UNIPA/XI/2026`, `077/PMB-HT/X/2026`, `034/SARPRAS/IX/2026`, `012/KMH/XI/2026`; variasi sumber, kategori, akses, tanggal Jul–Des 2026; 2 surat terhapus), lampiran contoh (berkas kecil status `bersih` dan `menunggu`), beberapa log aktivitas. Idempoten via `get_or_create(nomor_surat=...)` / username.
- `README.md` & `docs/DEPLOYMENT-CLOUDPANEL.md` & `docs/OPERATIONS.md`: tulis lengkap sesuai butir "Deployment CloudPanel" pada spec §14 (langkah CloudPanel UI, `.env`, `install.sh`, `buat_admin`, `setup-systemd.sh`, vhost `client_max_body_size 20m`, SSL, ClamAV `apt install clamav-daemon` + konfigurasi `TCPSocket 3310`/`TCPAddr 127.0.0.1` + `systemctl restart clamav-daemon`, Google Cloud Console OAuth client + redirect URI, cron backup `0 2 * * 0` waktu server, restore drill, monitoring `/healthz/`, upgrade, troubleshooting 502/413/karantina/static/DB).

- [ ] **Step 1: Test gagal dulu** — `tests/core/test_prod_settings.py`: `test_settings_prod_aman` (subprocess `python -c "import config.settings.prod as s; ..."` dengan env terisi → `DEBUG is False`, `SESSION_COOKIE_SECURE is True`, `CSRF_COOKIE_SECURE is True`, `SECURE_HSTS_SECONDS > 0`, `SCAN_BACKEND == 'clamd'` default), `test_prod_menolak_scan_dev_noop` (env `SCAN_BACKEND=dev-noop` → subprocess exit ≠ 0 dengan `ImproperlyConfigured`), `test_check_deploy_lulus` (subprocess `manage.py check --deploy` dengan `DJANGO_SETTINGS_MODULE=config.settings.prod` + env → returncode 0), `test_file_deploy_ada_dan_placeholder_lengkap` (cek keberadaan berkas deploy, `bash -n` tidak tersedia di Windows → cek sintaks dasar: shebang `#!/usr/bin/env bash`, `set -euo pipefail`). `tests/arsip/test_seed_demo.py`: `test_seed_demo_membuat_data_dan_idempoten` (call_command dua kali → jumlah user/kategori/surat tidak berlipat), `test_seed_demo_ditolak_bila_debug_false` (override DEBUG=False → CommandError).
- [ ] **Step 2: Jalankan → FAIL** — `python -m pytest tests/core/test_prod_settings.py tests/arsip/test_seed_demo.py -q`.
- [ ] **Step 3: Implementasi** seluruh berkas deploy, seed_demo, dokumentasi.
- [ ] **Step 4: Jalankan test → PASS**.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: cloudpanel deploy kit, backup/restore scripts, demo seed, docs"`.

---

### Task 15: Verifikasi menyeluruh, perbaikan, dan penutupan

**Files:**
- Modify: berkas apa pun yang ditemukan bermasalah; `docs/OPERATIONS.md` (catatan hasil verifikasi)
- Test: seluruh `tests/`

- [ ] **Step 1: Suite penuh + coverage** — `python -m pytest --cov=apps --cov=config --cov-report=term-missing -q` → semua PASS; statements coverage ≥ 85% (tambah test untuk baris penting yang belum tercakup bila kurang).
- [ ] **Step 2: Cek Django** — `python manage.py check`; jalankan `check --deploy` dengan settings prod + env dummy → tanpa error.
- [ ] **Step 3: Build aset final** — `npm run build:css`; pastikan `static/css/app.css` memuat kelas baru; cek tidak ada URL CDN di template (`grep -R "cdn\.\|unpkg\|googleapis" templates/ static/js/` → kosong).
- [ ] **Step 4: Smoke manual dengan `seed_demo`** — `python manage.py migrate`, `python manage.py seed_demo`, jalankan `python manage.py runserver 127.0.0.1:8001` di latar; cek via browser/curl: `/masuk/`, login admin → `/dashboard/`, `/surat/`, `/surat/tambah/`, detail, `/sampah/`, `/kategori/`, `/pengguna/`, `/log/`, `/pengaturan/`; login pengguna → arsip umum; uji viewport mobile 390px (drawer, kartu) & desktop 1440px; tidak ada error console/500.
- [ ] **Step 5: Rapikan git** — pastikan `.env`, `storage/`, `.venv/`, `.tools/`, `staticfiles/`, `db.sqlite3` tidak ter-commit; `git status` bersih; commit akhir `chore: final verification fixes`.
- [ ] **Step 6: Laporan akhir ke pengguna** — ringkas: perintah menjalankan lokal, hasil test & coverage, lokasi dokumen deployment, langkah yang perlu dilakukan di server CloudPanel (termasuk ClamAV, Google OAuth, backup off-site).

---

## Self-Review Checklist (sudah dijalankan saat menulis)

- **Spec coverage:** §8 model → Task 2; §9 izin → Task 5, 6, 8, 10–13; §10.1–10.2 login/Google → Task 3; §10.3 unggah/karantina → Task 7–8; §10.4 unduh/pratinjau → Task 6; §10.5 dashboard → Task 9; §10.6 daftar → Task 5; §10.7 form → Task 8; §10.8 detail → Task 6; §10.9 sampah → Task 6; §10.10 kategori → Task 10; §10.11 pengguna → Task 11; §10.12 log → Task 12; §10.13 pengaturan → Task 13; §10.14 healthz → Task 1; §11 UI/aset → Task 1, 4, 5, 6, 8, 9, 10, 11, 12, 13; §12 keamanan → Task 3, 6, 7, 14; §13 performa → Task 5, 6, 9; §14 deployment → Task 14; §15 testing → tiap task + Task 15.
- **Review Focus:** kelima butir punya test di task terkait (lihat rujukan di atas).
- **Konsistensi nama:** `boleh_diunduh`, `status_scan`, `tingkat_terlihat`, nama-nama view/URL, `UnggahanSementara`, `Lampiran`, `konversi_ke_lampiran`, `scan_objek`, `catat_aktivitas` dipakai konsisten di task-task berikutnya.
