"""Model domain arsip surat: Kategori, Surat, Lampiran, staging unggahan, log aktivitas."""
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone

from apps.core.storage import private_storage

from .konstanta import EKSTENSI_DIIZINKAN


class AppendOnlyError(Exception):
    """Dilempar saat ada upaya mengubah/menghapus log aktivitas."""


class SumberPenerimaan(models.TextChoices):
    EMAIL = "email", "Email"
    WHATSAPP = "whatsapp", "WhatsApp"
    SCAN = "scan", "Scan/Dokumen"


class TingkatAkses(models.TextChoices):
    UMUM = "umum", "Umum"
    INTERNAL = "internal", "Internal"
    SANGAT_RAHASIA = "sangat_rahasia", "Sangat Rahasia"


class StatusScan(models.TextChoices):
    MENUNGGU = "menunggu", "Karantina"
    MEMINDAI = "memindai", "Memindai"
    BERSIH = "bersih", "Bersih"
    DITOLAK = "ditolak", "Ditolak"


class StatusUnggahan(models.TextChoices):
    MENGUNGGAH = "mengunggah", "Mengunggah"
    MENUNGGU = "menunggu", "Karantina"
    MEMINDAI = "memindai", "Memindai"
    BERSIH = "bersih", "Bersih"
    DITOLAK = "ditolak", "Ditolak"


class JenisAktivitas(models.TextChoices):
    LOGIN_SUKSES = "LOGIN_SUKSES", "Login berhasil"
    LOGIN_GAGAL = "LOGIN_GAGAL", "Login gagal"
    LOGIN_GOOGLE = "LOGIN_GOOGLE", "Login Google"
    LOGOUT = "LOGOUT", "Keluar"
    TAMBAH_SURAT = "TAMBAH_SURAT", "Tambah surat"
    UBAH_SURAT = "UBAH_SURAT", "Ubah surat"
    SOFT_DELETE = "SOFT_DELETE", "Hapus surat (soft delete)"
    PULIHKAN_SURAT = "PULIHKAN_SURAT", "Pulihkan surat"
    UNGGAH_LAMPIRAN = "UNGGAH_LAMPIRAN", "Unggah lampiran"
    HAPUS_LAMPIRAN = "HAPUS_LAMPIRAN", "Hapus lampiran"
    TOLAK_BERKAS = "TOLAK_BERKAS", "Tolak berkas"
    UNDUH_BERKAS = "UNDUH_BERKAS", "Unduh berkas"
    BUKA_RAHASIA = "BUKA_RAHASIA", "Buka arsip sangat rahasia"
    TAMBAH_KATEGORI = "TAMBAH_KATEGORI", "Tambah kategori"
    UBAH_KATEGORI = "UBAH_KATEGORI", "Ubah kategori"
    HAPUS_KATEGORI = "HAPUS_KATEGORI", "Hapus kategori"
    TAMBAH_PENGGUNA = "TAMBAH_PENGGUNA", "Tambah pengguna"
    UBAH_PENGGUNA = "UBAH_PENGGUNA", "Ubah pengguna"
    RESET_SANDI = "RESET_SANDI", "Reset kata sandi"
    UBAH_BRANDING = "UBAH_BRANDING", "Ubah branding"
    UBAH_PENGATURAN = "UBAH_PENGATURAN", "Ubah pengaturan"


class Kategori(models.Model):
    nama = models.CharField(max_length=100, unique=True)
    deskripsi = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Kategori"
        verbose_name_plural = "Kategori"
        ordering = ["nama"]

    def __str__(self):
        return self.nama


class SuratQuerySet(models.QuerySet):
    def cari(self, q):
        q = (q or "").strip()
        if not q:
            return self
        return self.filter(
            Q(nomor_surat__icontains=q)
            | Q(perihal__icontains=q)
            | Q(pengirim__icontains=q)
            | Q(lokasi_fisik__icontains=q)
        )

    def terlihat_oleh(self, user):
        if user is not None and getattr(user, "is_authenticated", False):
            if user.role in ("admin", "pimpinan"):
                return self
            if user.role == "petugas":
                return self.filter(tingkat_akses__in=[TingkatAkses.UMUM, TingkatAkses.INTERNAL])
        return self.filter(tingkat_akses=TingkatAkses.UMUM)

    def dengan_jumlah_lampiran(self):
        return self.annotate(jumlah_lampiran=Count("lampiran"))


class SuratManager(models.Manager.from_queryset(SuratQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class Surat(models.Model):
    nomor_surat = models.CharField(max_length=120, db_index=True)
    perihal = models.CharField(max_length=255, db_index=True)
    pengirim = models.CharField(max_length=200, db_index=True)
    tanggal_surat = models.DateField(db_index=True)
    tanggal_diterima = models.DateField(db_index=True)
    kategori = models.ForeignKey(Kategori, on_delete=models.PROTECT, related_name="surat", db_index=True)
    sumber = models.CharField(max_length=20, choices=SumberPenerimaan.choices, db_index=True)
    tingkat_akses = models.CharField(
        max_length=20, choices=TingkatAkses.choices, default=TingkatAkses.UMUM, db_index=True
    )
    deskripsi = models.TextField(blank=True)
    lokasi_fisik = models.CharField(max_length=255, blank=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="surat_dibuat"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="surat_diubah",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="surat_dihapus",
        null=True,
        blank=True,
    )

    objects = SuratManager()
    all_objects = models.Manager()

    class Meta:
        verbose_name = "Surat"
        verbose_name_plural = "Surat"
        ordering = ["-tanggal_diterima", "-id"]
        indexes = [
            models.Index(fields=["deleted_at", "tanggal_diterima"], name="surat_del_tgl_idx"),
            models.Index(fields=["tingkat_akses", "deleted_at"], name="surat_akses_del_idx"),
        ]

    def __str__(self):
        return f"{self.nomor_surat} — {self.perihal}"

    def hapus_lunak(self, user):
        self.deleted_at = timezone.now()
        self.deleted_by = user
        self.save(update_fields=["deleted_at", "deleted_by", "updated_at"])

    def pulihkan(self):
        self.deleted_at = None
        self.deleted_by = None
        self.save(update_fields=["deleted_at", "deleted_by", "updated_at"])


def lampiran_upload_to(instance, filename):
    ekstensi = (instance.ekstensi or "berkas").lower()
    if ekstensi not in EKSTENSI_DIIZINKAN:
        ekstensi = "berkas"
    return f"lampiran/{uuid.uuid4().hex}.{ekstensi}"


class Lampiran(models.Model):
    surat = models.ForeignKey(Surat, on_delete=models.CASCADE, related_name="lampiran")
    nama_asli = models.CharField(max_length=255)
    file = models.FileField(storage=private_storage, upload_to=lampiran_upload_to, max_length=255, blank=True)
    ukuran = models.BigIntegerField(default=0)
    ekstensi = models.CharField(max_length=16, blank=True)
    mime_type = models.CharField(max_length=100, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    status_scan = models.CharField(
        max_length=20, choices=StatusScan.choices, default=StatusScan.MENUNGGU, db_index=True
    )
    alasan_ditolak = models.CharField(max_length=200, blank=True)
    scan_selesai_at = models.DateTimeField(null=True, blank=True)
    scan_percobaan = models.IntegerField(default=0)
    scan_berikutnya_pada = models.DateTimeField(null=True, blank=True)
    diunggah_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="lampiran_diunggah"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Lampiran"
        verbose_name_plural = "Lampiran"
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.nama_asli} ({self.get_status_scan_display()})"

    @property
    def boleh_diunduh(self) -> bool:
        return self.status_scan == StatusScan.BERSIH


class UnggahanSementara(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pengguna = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="unggahan_sementara"
    )
    nama_asli = models.CharField(max_length=255)
    ukuran_diklaim = models.BigIntegerField()
    ukuran_diterima = models.BigIntegerField(default=0)
    ekstensi = models.CharField(max_length=16, blank=True)
    mime_type = models.CharField(max_length=100, blank=True)
    file = models.FileField(storage=private_storage, upload_to="staging/", max_length=255, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=20, choices=StatusUnggahan.choices, default=StatusUnggahan.MENGUNGGAH
    )
    alasan_ditolak = models.CharField(max_length=200, blank=True)
    scan_percobaan = models.IntegerField(default=0)
    scan_berikutnya_pada = models.DateTimeField(null=True, blank=True)
    scan_selesai_at = models.DateTimeField(null=True, blank=True)
    dibuat_pada = models.DateTimeField(auto_now_add=True)
    kedaluwarsa_pada = models.DateTimeField()

    class Meta:
        verbose_name = "Unggahan Sementara"
        verbose_name_plural = "Unggahan Sementara"
        ordering = ["dibuat_pada"]

    def save(self, *args, **kwargs):
        if not self.kedaluwarsa_pada:
            self.kedaluwarsa_pada = timezone.now() + timedelta(hours=24)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nama_asli


class ActivityLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AppendOnlyError("Log aktivitas bersifat append-only; update tidak diizinkan.")

    def delete(self):
        raise AppendOnlyError("Log aktivitas bersifat append-only; hapus tidak diizinkan.")


class ActivityLog(models.Model):
    waktu = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="log_aktivitas",
    )
    username_snapshot = models.CharField(max_length=150, blank=True)
    nama_snapshot = models.CharField(max_length=150, blank=True)
    peran_snapshot = models.CharField(max_length=20, blank=True)
    jenis = models.CharField(max_length=40, choices=JenisAktivitas.choices, db_index=True)
    objek_tipe = models.CharField(max_length=40, blank=True)
    objek_id = models.CharField(max_length=64, blank=True)
    objek_label = models.CharField(max_length=255, blank=True)
    ringkasan = models.CharField(max_length=500, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    objects = ActivityLogQuerySet.as_manager()

    class Meta:
        verbose_name = "Log Aktivitas"
        verbose_name_plural = "Log Aktivitas"
        ordering = ["-waktu", "-id"]

    def __str__(self):
        return f"{self.waktu} {self.jenis} {self.objek_label}"

    def save(self, *args, **kwargs):
        if not self._state.adding or self.pk is not None:
            raise AppendOnlyError("Log aktivitas bersifat append-only; perubahan tidak diizinkan.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("Log aktivitas bersifat append-only; hapus tidak diizinkan.")
