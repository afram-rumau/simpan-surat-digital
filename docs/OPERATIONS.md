# Panduan Operasional — Simpan Surat Digital

## 1. Backup

- **Jadwal:** mingguan, setiap Minggu 02:00 waktu server (cron site user — lihat `docs/DEPLOYMENT-CLOUDPANEL.md` langkah 11).
- **Isi:** dump database MySQL (`--single-transaction`) + arsip folder penyimpanan privat dan branding.
- **Enkripsi:** GPG (`BACKUP_GPG_RECIPIENT` untuk kunci publik, atau `BACKUP_GPG_PASSPHRASE_FILE` untuk symmetric).
  Kunci/passphrase disimpan terpisah dari server (oleh Administrator kampus).
- **Lokasi:** `BACKUP_DIR` pada penyimpanan off-site (mount/disk eksternal). Jangan simpan hanya di server utama.
- **Retensi:** `BACKUP_KEEP` (default 4) salinan mingguan terbaru; salinan lebih lama dihapus otomatis.

### Uji pemulihan (restore drill) — disarankan tiap bulan

1. Siapkan lingkungan uji (server staging atau database baru `simpan_surat_uji`).
2. Jalankan:

```bash
bash deploy/cloudpanel/restore.sh /mnt/backup-kampus/simpan-surat/simpan-surat-YYYYMMDD-HHMMSS --ya
```

3. Perintah di atas menimpa database & penyimpanan tujuan. Pada server staging, sesuaikan `.env` staging.
4. Muat ulang layanan: `sudo systemctl restart simpan-surat simpan-surat-worker`.
5. Verifikasi: buka `/healthz/`, login, cari beberapa surat, **unduh & pratinjau lampiran** (pastikan berkas privat kembali), buka halaman Pengaturan.
6. Catat tanggal & hasil drill.

> Catatan: berkas cadangan `.gpg` membutuhkan kunci privat GPG (atau passphrase) yang sesuai.

### Pemulihan darurat produksi

```bash
sudo systemctl stop simpan-surat simpan-surat-worker
bash deploy/cloudpanel/restore.sh /path/backup/simpan-surat-YYYYMMDD-HHMMSS --ya
sudo systemctl start simpan-surat simpan-surat-worker
curl -s https://arsip.stkiphermontimika.ac.id/healthz/
```

## 2. Pemantauan

- **Health endpoint:** `GET /healthz/` → 200 `{"status":"ok"}` (503 bila database bermasalah). Cocok untuk Uptime Kuma / monitoring internal.
- **Log layanan:** `journalctl -u simpan-surat -u simpan-surat-worker -f`; log Nginx CloudPanel.
- **Kapasitas disk:** halaman **Pengaturan & Branding** (bar kapasitas HDD) — lampiran maks. 1 GB/surat, sisakan ruang untuk unggahan sementara & karantina.
- **Antivirus:** status ClamAV di halaman Pengaturan; `clamd` & `freshclam` harus aktif.
- **Log aktivitas aplikasi:** menu **Log Aktivitas** (append-only) untuk audit login, unggah, unduh arsip Sangat Rahasia, perubahan data.

## 3. Pemeliharaan rutin

| Frekuensi | Kegiatan |
|---|---|
| Harian (otomatis) | `freshclam` memperbarui definisi virus; worker `scan_worker` memproses antrean karantina tiap 2 detik. |
| Mingguan | Cek log backup di `~/logs/backup.log`; pastikan berkas cadangan baru ada di `BACKUP_DIR`. |
| Mingguan (otomatis) | `bersihkan_unggahan` — tambahkan cron `15 1 * * * cd $APP && ./venv/bin/python manage.py bersihkan_unggahan` untuk membuang staging kedaluwarsa (>24 jam). |
| Bulanan | Uji restore; cek pembaruan keamanan OS (`apt update && apt upgrade`); tinjau daftar pengguna & peran. |
| Saat perlu | Upgrade aplikasi (langkah 13 panduan deployment). |

## 4. Manajemen pengguna & keamanan

- Reset kata sandi dilakukan Administrator melalui menu **Pengguna & Peran → Reset** (sandi sementara ditampilkan sekali).
- Menonaktifkan pengguna: tombol **Nonaktifkan** (riwayat & log tetap tersimpan).
- Sistem mencegah Administrator terakhir dinonaktifkan/diturunkan.
- Kredensial rahasia hanya di `.env` (izin `600`), tidak di database maupun repositori.
- Login dengan Google hanya untuk email yang terdaftar & aktif; tautan akun (`google_sub`) tercatat setelah login Google pertama.

## 5. Penanganan insiden singkat

- **Lampiran menumpuk di karantina:** cek `systemctl status clamav-daemon` dan `systemctl status simpan-surat-worker`; pada halaman Pengaturan pastikan Status Pemindai "Tersedia".
- **Disk hampir penuh:** kosongkan staging kedaluwarsa (`manage.py bersihkan_unggahan`), perbesar penyimpanan, atau arsipkan berkas lama sesuai kebijakan retensi kampus (aplikasi belum menyediakan hapus permanen).
- **Curiga akun dibobol:** nonaktifkan akun, reset sandi, tinjau **Log Aktivitas** (filter pengguna & tanggal).
