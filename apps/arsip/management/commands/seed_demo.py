"""Isi data contoh untuk pengembangan/demo (hanya saat DEBUG=True)."""
import io
import zipfile
from datetime import date

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from apps.arsip.models import (
    ActivityLog,
    JenisAktivitas,
    Kategori,
    Lampiran,
    StatusScan,
    Surat,
    TingkatAkses,
)
from apps.arsip.services.log import catat_aktivitas
from apps.core.models import Pengaturan
from apps.core.storage import private_storage

SANDI_DEMO = "Demo12345!"

PENGGUNA = [
    ("m.wenda", "m.wenda@stkip-hermon.ac.id", "Dr. Markus Wenda", Role.ADMIN),
    ("s.rahmawati", "s.rahmawati@stkip-hermon.ac.id", "Siti Rahmawati", Role.PETUGAS),
    ("y.kogoya", "y.kogoya@stkip-hermon.ac.id", "Pdt. Yonas Kogoya", Role.PIMPINAN),
    ("y.rumbiak", "y.rumbiak@stkip-hermon.ac.id", "Yohanes Rumbiak", Role.PENGGUNA),
]

KATEGORI = [
    ("Akademik", "Edaran LLDIKTI, kurikulum, dan jadwal perkuliahan."),
    ("Keuangan & Aset", "RAB yayasan, pengadaan sarana, dan laporan audit."),
    ("Kepegawaian", "SK pengangkatan dosen, cuti, dan evaluasi kinerja."),
    ("Kemahasiswaan", "Surat terkait kegiatan BEM, UKM, KIP Kuliah, dan lomba mahasiswa."),
]

SURAT = [
    ("114/LLDIKTI14/2026", "Edaran Jadwal Pelaporan PDDIKTI Semester Gasal", "LLDIKTI Wilayah XIV", date(2026, 12, 18), date(2026, 12, 18), "Akademik", "email", "umum", "Lemari A1 / Rak 02", "Edaran resmi pelaporan PDDIKTI."),
    ("048/YPK-HT/XII/2026", "Rencana Anggaran Belanja Kampus 2027", "Yayasan Hermon", date(2026, 12, 16), date(2026, 12, 16), "Keuangan & Aset", "scan", "internal", "Lemari B2 / Rak 04", "Untuk ditinjau pada rapat senat."),
    ("009/SENAT-RHS/2026", "Berita Acara Evaluasi Dosen Tetap", "Senat Akademik", date(2026, 12, 12), date(2026, 12, 12), "Kepegawaian", "whatsapp", "sangat_rahasia", "Brankas Pimpinan 01", "Dokumen rahasia pimpinan."),
    ("089/KIP-K/XII/2026", "Sosialisasi Pencairan Beasiswa KIP Kuliah Tahap II", "Puslapdik Kemendikbudristek", date(2026, 12, 15), date(2026, 12, 15), "Kemahasiswaan", "email", "umum", "Rak B-04", "Informasi pencairan KIP Kuliah."),
    ("021/PEMKAB-MMK/XII/2026", "Undangan Seminar Pendidikan Daerah Mimika", "Dinas Pendidikan Kab. Mimika", date(2026, 12, 11), date(2026, 12, 11), "Akademik", "email", "umum", "Map C-01", "Undangan seminar daerah."),
    ("302/LPPM-UNIPA/XI/2026", "Panggilan Artikel Jurnal Ilmiah Keguruan Papua", "LPPM Universitas Papua", date(2026, 11, 29), date(2026, 11, 29), "Akademik", "email", "umum", "Lemari A-01", "Call for papers jurnal."),
    ("012/KMH/XI/2026", "Undangan Kegiatan Kemahasiswaan", "BEM STKIP Hermon", date(2026, 11, 20), date(2026, 11, 20), "Kemahasiswaan", "whatsapp", "internal", "Lemari C1", "Kegiatan mahasiswa semester gasal."),
    ("077/PMB-HT/X/2026", "Draf Pengumuman Gelombang III (Duplikat)", "Panitia PMB", date(2026, 10, 14), date(2026, 10, 14), "Kemahasiswaan", "scan", "umum", "Lemari D1", "Duplikat, dihapus."),
    ("034/SARPRAS/IX/2026", "Penawaran Pengadaan Proyektor Kelas", "CV Cahaya Timur", date(2026, 9, 9), date(2026, 9, 9), "Keuangan & Aset", "scan", "internal", "Lemari B3", "Penawaran pengadaan."),
    ("009/STKIP-HT/VIII/2026", "Surat Tugas Dosen Pembimbing", "LPPM STKIP Hermon", date(2026, 8, 12), date(2026, 8, 12), "Kepegawaian", "scan", "internal", "Lemari C2", "Surat tugas pembimbing."),
    ("055/STKIP-HT/VII/2026", "Laporan Kegiatan Workshop Kurikulum", "Program Studi PGSD", date(2026, 7, 15), date(2026, 7, 15), "Akademik", "email", "umum", "Lemari A2", "Laporan workshop kurikulum."),
    ("001/YPK-HT/I/2026", "Pengumuman Libur Semester", "Yayasan Hermon", date(2026, 1, 5), date(2026, 1, 5), "Kepegawaian", "email", "internal", "Papan Informasi", "Pengumuman libur semester."),
]

LAMPIRAN = {
    "114/LLDIKTI14/2026": [
        ("Edaran_PDDIKTI.pdf", "pdf", StatusScan.BERSIH),
        ("Lampiran_Jadwal.zip", "zip", StatusScan.BERSIH),
    ],
    "048/YPK-HT/XII/2026": [
        ("Surat_Pengantar_RAB.pdf", "pdf", StatusScan.BERSIH),
        ("Lampiran_Teknis.zip", "zip", StatusScan.MENUNGGU),
    ],
    "009/SENAT-RHS/2026": [("Berita_Acara_Evaluasi.pdf", "pdf", StatusScan.BERSIH)],
    "089/KIP-K/XII/2026": [("Panduan_KIP_Kuliah.pdf", "pdf", StatusScan.BERSIH)],
}

TERHAPUS = {"077/PMB-HT/X/2026": "s.rahmawati", "034/SARPRAS/IX/2026": "m.wenda"}


def _isi_pdf(judul: str) -> bytes:
    return f"%PDF-1.4\n% Data demo Simpan Surat Digital: {judul}\n%%EOF\n".encode("utf-8")


def _isi_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("daftar_lampiran.txt", "Data demo Simpan Surat Digital.\n")
    return buf.getvalue()


class Command(BaseCommand):
    help = "Mengisi data contoh (pengguna, kategori, surat, lampiran, log). Khusus DEBUG=True."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo hanya untuk pengembangan (DEBUG=True).")

        Pengaturan.load()
        pengguna = self._buat_pengguna()
        kategori = self._buat_kategori()
        jumlah_surat = self._buat_surat(pengguna, kategori)
        self._buat_log(pengguna)

        self.stdout.write(
            self.style.SUCCESS(
                f"Data demo siap: {len(pengguna)} pengguna, {len(kategori)} kategori, {jumlah_surat} surat."
            )
        )
        self.stdout.write(
            "Login demo: m.wenda@stkip-hermon.ac.id / Demo12345! (Administrator), "
            "s.rahmawati@ (Petugas), y.kogoya@ (Pimpinan), y.rumbiak@ (Pengguna biasa)."
        )

    def _buat_pengguna(self):
        hasil = {}
        for username, email, nama, role in PENGGUNA:
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=SANDI_DEMO,
                    nama_lengkap=nama,
                    role=role,
                )
            hasil[username] = user
        return hasil

    def _buat_kategori(self):
        hasil = {}
        for nama, deskripsi in KATEGORI:
            kat, _ = Kategori.objects.get_or_create(nama=nama, defaults={"deskripsi": deskripsi})
            hasil[nama] = kat
        return hasil

    def _buat_surat(self, pengguna, kategori):
        jumlah = 0
        admin = pengguna["m.wenda"]
        petugas = pengguna["s.rahmawati"]

        for nomor, perihal, pengirim, tgl_surat, tgl_terima, nama_kat, sumber, akses, lokasi, deskripsi in SURAT:
            pembuat = petugas if akses in ("umum", "internal") and nomor not in ("048/YPK-HT/XII/2026", "034/SARPRAS/IX/2026") else admin
            surat, dibuat = Surat.all_objects.get_or_create(
                nomor_surat=nomor,
                defaults={
                    "perihal": perihal,
                    "pengirim": pengirim,
                    "tanggal_surat": tgl_surat,
                    "tanggal_diterima": tgl_terima,
                    "kategori": kategori[nama_kat],
                    "sumber": sumber,
                    "tingkat_akses": akses,
                    "lokasi_fisik": lokasi,
                    "deskripsi": deskripsi,
                    "created_by": pembuat,
                    "updated_by": pembuat,
                },
            )
            if dibuat:
                jumlah += 1

            if nomor in TERHAPUS and surat.deleted_at is None:
                surat.hapus_lunak(pengguna[TERHAPUS[nomor]])

            if nomor in LAMPIRAN and not surat.lampiran.exists():
                for nama_berkas, ekstensi, status in LAMPIRAN[nomor]:
                    isi = _isi_zip() if ekstensi == "zip" else _isi_pdf(nama_berkas)
                    nama_simpan = private_storage.save(
                        f"lampiran/demo-{surat.pk}-{abs(hash(nama_berkas)) % 10**8}.{ekstensi}",
                        ContentFile(isi),
                    )
                    Lampiran.objects.create(
                        surat=surat,
                        nama_asli=nama_berkas,
                        file=nama_simpan,
                        ukuran=len(isi),
                        ekstensi=ekstensi,
                        mime_type="application/zip" if ekstensi == "zip" else "application/pdf",
                        status_scan=status,
                        diunggah_oleh=pembuat,
                    )
        return jumlah

    def _buat_log(self, pengguna):
        if ActivityLog.objects.exists():
            return
        admin = pengguna["m.wenda"]
        petugas = pengguna["s.rahmawati"]
        pimpinan = pengguna["y.kogoya"]
        catat_aktivitas(admin, JenisAktivitas.LOGIN_SUKSES, objek_tipe="login", objek_label="m.wenda", ringkasan="Masuk dengan kata sandi", ip="10.20.1.10")
        catat_aktivitas(petugas, JenisAktivitas.TAMBAH_SURAT, objek_tipe="surat", objek_id="1", objek_label="114/LLDIKTI14/2026", ringkasan="Sumber: Email • Akses: Umum")
        catat_aktivitas(petugas, JenisAktivitas.UNGGAH_LAMPIRAN, objek_tipe="lampiran", objek_id="1", objek_label="114/LLDIKTI14/2026", ringkasan="12,4 MB PDF • Status: Bersih")
        catat_aktivitas(pimpinan, JenisAktivitas.UNDUH_BERKAS, objek_tipe="lampiran", objek_id="3", objek_label="009/SENAT-RHS/2026", ringkasan="PDF • Status: Bersih • Akses Sangat Rahasia", ip="10.20.1.44")
        catat_aktivitas(admin, JenisAktivitas.PULIHKAN_SURAT, objek_tipe="surat", objek_id="7", objek_label="012/KMH/XI/2026", ringkasan="Dipulihkan dari Kotak Sampah")
