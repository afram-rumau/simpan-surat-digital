"""Statistik dashboard yang sudah difilter izin peran."""
from datetime import date

from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.arsip.akses import surat_terlihat_qs
from apps.arsip.konstanta import label_sumber
from apps.arsip.models import SumberPenerimaan, StatusScan

BULAN_LABEL = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
WARNA_SUMBER = {
    "email": "var(--c-primary)",
    "whatsapp": "var(--c-accent)",
    "scan": "#1D4ED8",
}


def rentang_default() -> tuple[date, date]:
    hari_ini = timezone.localdate()
    return date(hari_ini.year, 1, 1), hari_ini


def _geser_bulan(tanggal: date, delta: int) -> date:
    total = tanggal.year * 12 + (tanggal.month - 1) + delta
    return date(total // 12, total % 12 + 1, 1)


def _kunci_bulan(nilai) -> tuple[int, int] | None:
    if nilai is None:
        return None
    return nilai.year, nilai.month


def statistik_dashboard(user, dari: date, sampai: date) -> dict:
    visible = surat_terlihat_qs(user).filter(tanggal_diterima__range=(dari, sampai))
    total = visible.count()

    hitung_sumber = {
        baris["sumber"]: int(baris["jumlah"])
        for baris in visible.values("sumber").annotate(jumlah=Count("id"))
    }
    sumber = []
    for kode, _ in SumberPenerimaan.choices:
        jumlah = hitung_sumber.get(kode, 0)
        sumber.append(
            {
                "kode": kode,
                "label": label_sumber(kode),
                "jumlah": jumlah,
                "persen": (jumlah / total * 100.0) if total else 0.0,
            }
        )

    # Tren bulanan maksimal 12 bulan terakhir dari periode.
    awal = max(date(dari.year, dari.month, 1), _geser_bulan(date(sampai.year, sampai.month, 1), -11))
    akhir = date(sampai.year, sampai.month, 1)

    masuk_map = {}
    for baris in (
        visible.annotate(bulan=TruncMonth("tanggal_diterima"))
        .values("bulan")
        .annotate(jumlah=Count("id"))
    ):
        kunci = _kunci_bulan(baris["bulan"])
        if kunci:
            masuk_map[kunci] = int(baris["jumlah"])

    terverifikasi_map = {}
    for baris in (
        visible.filter(lampiran__isnull=False)
        .exclude(
            lampiran__status_scan__in=[StatusScan.MENUNGGU, StatusScan.MEMINDAI, StatusScan.DITOLAK]
        )
        .annotate(bulan=TruncMonth("tanggal_diterima"))
        .values("bulan")
        .annotate(jumlah=Count("id", distinct=True))
    ):
        kunci = _kunci_bulan(baris["bulan"])
        if kunci:
            terverifikasi_map[kunci] = int(baris["jumlah"])

    bulanan = []
    kursor = awal
    while kursor <= akhir:
        kunci = (kursor.year, kursor.month)
        bulanan.append(
            {
                "kunci": f"{kursor.year:04d}-{kursor.month:02d}",
                "label": BULAN_LABEL[kursor.month - 1],
                "masuk": masuk_map.get(kunci, 0),
                "terverifikasi": terverifikasi_map.get(kunci, 0),
            }
        )
        kursor = _geser_bulan(kursor, 1)

    maks_bulan = max([max(b["masuk"], b["terverifikasi"]) for b in bulanan] or [0])
    for b in bulanan:
        b["masuk_bar"] = (b["masuk"] / maks_bulan * 100.0) if maks_bulan else 0.0
        b["terverifikasi_bar"] = (b["terverifikasi"] / maks_bulan * 100.0) if maks_bulan else 0.0

    baris_kategori = list(
        visible.values("kategori__nama").annotate(jumlah=Count("id")).order_by("-jumlah", "kategori__nama")
    )
    maks_kategori = int(baris_kategori[0]["jumlah"]) if baris_kategori else 0
    kategori = [
        {
            "nama": baris["kategori__nama"],
            "jumlah": int(baris["jumlah"]),
            "persen_bar": (int(baris["jumlah"]) / maks_kategori * 100.0) if maks_kategori else 0.0,
        }
        for baris in baris_kategori
    ]

    if total:
        bagian = []
        kumulatif = 0.0
        for s in sumber:
            awal_persen = kumulatif
            kumulatif += s["persen"]
            bagian.append(
                f"{WARNA_SUMBER[s['kode']]} {awal_persen:.2f}% {min(kumulatif, 100.0):.2f}%"
            )
        donat_gradient = "conic-gradient(" + ", ".join(bagian) + ")"
    else:
        donat_gradient = "conic-gradient(#E2E8F0 0% 100%)"

    terbaru = list(
        visible.select_related("kategori").order_by("-tanggal_diterima", "-id")[:5]
    )

    return {
        "total": total,
        "sumber": sumber,
        "bulanan": bulanan,
        "kategori": kategori,
        "donat_gradient": donat_gradient,
        "terbaru": terbaru,
    }
