"""Konstanta domain arsip surat."""

MAKS_PER_SURAT = 1024**3  # 1 GiB

# ekstensi -> kategori
EKSTENSI_DIIZINKAN: dict[str, str] = {
    "pdf": "dokumen",
    "doc": "dokumen",
    "docx": "dokumen",
    "xls": "dokumen",
    "xlsx": "dokumen",
    "ppt": "dokumen",
    "pptx": "dokumen",
    "txt": "dokumen",
    "odt": "dokumen",
    "ods": "dokumen",
    "odp": "dokumen",
    "jpg": "gambar",
    "jpeg": "gambar",
    "png": "gambar",
    "webp": "gambar",
    "gif": "gambar",
    "zip": "arsip",
    "rar": "arsip",
}

TIPE_PRATINJAU_INLINE: dict[str, str] = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}

LABEL_SUMBER = {
    "email": "Email",
    "whatsapp": "WhatsApp",
    "scan": "Scan/Dokumen",
}

LABEL_AKSES = {
    "umum": "Umum",
    "internal": "Internal",
    "sangat_rahasia": "Sangat Rahasia",
}

LABEL_STATUS = {
    "mengunggah": "Mengunggah",
    "menunggu": "Karantina",
    "memindai": "Memindai",
    "bersih": "Bersih",
    "ditolak": "Ditolak",
}


def label_sumber(kode: str) -> str:
    return LABEL_SUMBER.get(kode, kode)


def label_akses(kode: str) -> str:
    return LABEL_AKSES.get(kode, kode)


def label_status(kode: str) -> str:
    return LABEL_STATUS.get(kode, kode)


def nama_berkas_aman(nama_asli: str, maks: int = 180) -> str:
    """Ambil nama dasar (tanpa path), buang karakter kontrol, batasi panjang, pertahankan ekstensi."""
    import os
    import unicodedata

    nama = unicodedata.normalize("NFKC", nama_asli or "")
    nama = nama.replace("\\", "/")
    nama = os.path.basename(nama)
    nama = "".join(ch for ch in nama if ch >= " " and ch != "\x7f").strip().strip(".")
    if not nama:
        return "berkas"
    batang, titik, ekstensi = nama.rpartition(".")
    if titik and 0 < len(ekstensi) <= 16:
        batang = batang[: max(1, maks - len(ekstensi) - 1)] or "berkas"
        return f"{batang}.{ekstensi}"
    return nama[:maks]
