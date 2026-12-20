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
