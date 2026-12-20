"""View daftar, detail, formulir, unduh/pratinjau, dan soft delete surat."""
import os
import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST

from apps.accounts.models import Role
from apps.accounts.permissions import peran_wajib
from apps.arsip.akses import boleh_tambah_surat, boleh_ubah_surat, boleh_lihat_surat, surat_terlihat_qs
from apps.arsip.forms import FilterSuratForm, SuratForm
from apps.arsip.konstanta import (
    EKSTENSI_DIIZINKAN,
    TIPE_PRATINJAU_INLINE,
    label_akses,
    label_status,
    label_sumber,
    nama_berkas_aman,
)
from apps.arsip.models import (
    JenisAktivitas,
    Lampiran,
    StatusUnggahan,
    Surat,
    TingkatAkses,
    UnggahanSementara,
)
from apps.arsip.services import unggahan as layanan_unggahan
from apps.arsip.services.log import log_dari_request
from apps.core.templatetags.ui import ukuran_berkas as format_ukuran

PER_VALID = ("10", "25", "50")
EKSTENSI_GAMBAR = ("jpg", "jpeg", "png", "webp", "gif")


@login_required
def daftar(request):
    form = FilterSuratForm(request.GET if request.GET else None, user=request.user)
    qs = surat_terlihat_qs(
        request.user,
        Surat.objects.dengan_jumlah_lampiran().select_related("kategori"),
    )
    qs = form.terapkan(qs, request.user)

    per = request.GET.get("per", "10")
    if per not in PER_VALID:
        per = "10"

    paginator = Paginator(qs, int(per))
    page_obj = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)
    querystring = params.urlencode()

    konteks = {
        "page_obj": page_obj,
        "total": paginator.count,
        "mulai": page_obj.start_index(),
        "akhir": page_obj.end_index(),
        "querystring": querystring,
        "per": per,
        "filter": form,
        "boleh_tambah": boleh_tambah_surat(request.user),
        "q": request.GET.get("q", ""),
        "kategori_id": request.GET.get("kategori", ""),
        "sumber": request.GET.get("sumber", ""),
        "akses": request.GET.get("akses", ""),
        "dari": request.GET.get("dari", ""),
        "sampai": request.GET.get("sampai", ""),
    }

    if request.user.is_pengguna:
        template = "arsip/surat_daftar_umum.html"
        partial = "arsip/_tabel_surat_umum.html"
    else:
        template = "arsip/surat_daftar.html"
        partial = "arsip/_tabel_surat.html"

    if request.headers.get("HX-Request") == "true":
        return render(request, partial, konteks)
    return render(request, template, konteks)


@login_required
def detail(request, pk):
    surat = get_object_or_404(
        Surat.objects.select_related("kategori", "created_by", "updated_by").prefetch_related("lampiran"),
        pk=pk,
    )
    if not boleh_lihat_surat(request.user, surat):
        raise Http404("Surat tidak ditemukan.")

    if surat.tingkat_akses == TingkatAkses.SANGAT_RAHASIA:
        log_dari_request(
            request,
            JenisAktivitas.BUKA_RAHASIA,
            objek_tipe="surat",
            objek_id=str(surat.pk),
            objek_label=surat.nomor_surat,
            ringkasan="Membuka detail surat Sangat Rahasia",
        )

    return render(
        request,
        "arsip/surat_detail.html",
        {
            "surat": surat,
            "lampiran_list": list(surat.lampiran.all()),
            "boleh_ubah": boleh_ubah_surat(request.user, surat),
            "ekstensi_gambar": EKSTENSI_GAMBAR,
        },
    )


def _ambil_lampiran(request, pk) -> Lampiran:
    lampiran = get_object_or_404(Lampiran.objects.select_related("surat"), pk=pk)
    if not boleh_lihat_surat(request.user, lampiran.surat):
        raise Http404("Lampiran tidak ditemukan.")
    return lampiran


def _ringkasan_unduh(lampiran: Lampiran) -> str:
    teks = f"{lampiran.ekstensi.upper() or 'BERKAS'} • Status: {label_status(lampiran.status_scan)}"
    if lampiran.surat.tingkat_akses == TingkatAkses.SANGAT_RAHASIA:
        teks += " • Akses Sangat Rahasia"
    return teks


@login_required
def unduh(request, pk):
    lampiran = _ambil_lampiran(request, pk)
    if not lampiran.boleh_diunduh:
        return HttpResponse(
            "Berkas masih dikarantina.", status=409, content_type="text/plain; charset=utf-8"
        )
    if not lampiran.file or not lampiran.file.storage.exists(lampiran.file.name):
        raise Http404("Berkas tidak ditemukan.")

    log_dari_request(
        request,
        JenisAktivitas.UNDUH_BERKAS,
        objek_tipe="lampiran",
        objek_id=str(lampiran.pk),
        objek_label=lampiran.surat.nomor_surat,
        ringkasan=_ringkasan_unduh(lampiran),
    )
    respons = FileResponse(
        lampiran.file.open("rb"),
        as_attachment=True,
        filename=nama_berkas_aman(lampiran.nama_asli),
        content_type="application/octet-stream",
    )
    respons["X-Content-Type-Options"] = "nosniff"
    return respons


def _parse_range(header: str, ukuran: int):
    """Parse satu rentang HTTP 'bytes=awal-akhir'. Kembalikan (awal, akhir) inklusif atau None."""
    if ukuran <= 0 or not header or not header.startswith("bytes="):
        return None
    spesifikasi = header[len("bytes="):].strip()
    if "," in spesifikasi or "-" not in spesifikasi:
        return None
    awal_teks, _, akhir_teks = spesifikasi.partition("-")
    try:
        if awal_teks == "":
            if akhir_teks == "":
                return None
            panjang = int(akhir_teks)
            if panjang <= 0:
                return None
            awal = max(0, ukuran - panjang)
            akhir = ukuran - 1
        else:
            awal = int(awal_teks)
            akhir = ukuran - 1 if akhir_teks == "" else int(akhir_teks)
    except ValueError:
        return None
    if awal < 0 or akhir < awal or awal >= ukuran:
        return None
    akhir = min(akhir, ukuran - 1)
    return awal, akhir


@login_required
def pratinjau(request, pk):
    lampiran = _ambil_lampiran(request, pk)
    if not lampiran.boleh_diunduh:
        return HttpResponse(
            "Berkas masih dikarantina.", status=409, content_type="text/plain; charset=utf-8"
        )
    content_type = TIPE_PRATINJAU_INLINE.get((lampiran.ekstensi or "").lower())
    if not content_type:
        return HttpResponse(
            "Pratinjau tidak tersedia untuk tipe berkas ini.",
            status=415,
            content_type="text/plain; charset=utf-8",
        )
    if not lampiran.file or not lampiran.file.storage.exists(lampiran.file.name):
        raise Http404("Berkas tidak ditemukan.")

    if lampiran.surat.tingkat_akses == TingkatAkses.SANGAT_RAHASIA:
        log_dari_request(
            request,
            JenisAktivitas.BUKA_RAHASIA,
            objek_tipe="lampiran",
            objek_id=str(lampiran.pk),
            objek_label=lampiran.surat.nomor_surat,
            ringkasan="Membuka pratinjau surat Sangat Rahasia",
        )

    ukuran = lampiran.ukuran or os.path.getsize(lampiran.file.path)
    nama = nama_berkas_aman(lampiran.nama_asli)
    rentang = request.META.get("HTTP_RANGE", "")

    if rentang:
        hasil = _parse_range(rentang, ukuran)
        if hasil is None:
            respons = HttpResponse(status=416)
            respons["Content-Range"] = f"bytes */{ukuran}"
            return respons
        awal, akhir = hasil
        panjang = akhir - awal + 1

        def iterator():
            with lampiran.file.open("rb") as berkas:
                berkas.seek(awal)
                sisa = panjang
                while sisa > 0:
                    potong = berkas.read(min(65536, sisa))
                    if not potong:
                        break
                    sisa -= len(potong)
                    yield potong

        respons = StreamingHttpResponse(iterator(), status=206, content_type=content_type)
        respons["Content-Range"] = f"bytes {awal}-{akhir}/{ukuran}"
        respons["Content-Length"] = str(panjang)
        respons["Accept-Ranges"] = "bytes"
    else:
        respons = FileResponse(lampiran.file.open("rb"), content_type=content_type)
        respons["Content-Length"] = str(ukuran)
        respons["Accept-Ranges"] = "bytes"

    respons["Content-Disposition"] = content_disposition_header(False, nama)
    respons["X-Content-Type-Options"] = "nosniff"
    return respons


@peran_wajib(Role.ADMIN)
@require_POST
def hapus(request, pk):
    surat = get_object_or_404(Surat, pk=pk)
    surat.hapus_lunak(request.user)
    log_dari_request(
        request,
        JenisAktivitas.SOFT_DELETE,
        objek_tipe="surat",
        objek_id=str(surat.pk),
        objek_label=surat.nomor_surat,
        ringkasan="Dipindahkan ke Kotak Sampah",
    )
    messages.success(request, "Surat dipindahkan ke Kotak Sampah.")
    return redirect("arsip:daftar")


# ---------------------------------------------------------------------------
# Tambah / Ubah surat + unggahan bertahap
# ---------------------------------------------------------------------------
STATUS_DITERIMA_UNGGAHAN = (
    StatusUnggahan.MENUNGGU,
    StatusUnggahan.MEMINDAI,
    StatusUnggahan.BERSIH,
)


def _konfigurasi_unggah(request) -> dict:
    placeholder = "00000000-0000-0000-0000-000000000000"

    def _pola(nama_url: str) -> str:
        return reverse(f"arsip:{nama_url}", args=[placeholder]).replace(placeholder, "__ID__")

    return {
        "mulaiUrl": reverse("arsip:unggahan_mulai"),
        "potonganUrl": _pola("unggahan_potongan"),
        "selesaiUrl": _pola("unggahan_selesai"),
        "statusUrl": _pola("unggahan_status"),
        "batalUrl": _pola("unggahan_batal"),
        "csrf": get_token(request),
        "maksTotal": int(settings.LAMPIRAN_MAKS_TOTAL_BYTES),
        "chunkMax": 4 * 1024 * 1024,
        "ekstensi": sorted(EKSTENSI_DIIZINKAN),
    }


def _konteks_form(request, form, surat) -> dict:
    return {
        "form": form,
        "surat": surat,
        "lampiran_list": list(surat.lampiran.all()) if surat is not None else [],
        "config_unggah": _konfigurasi_unggah(request),
    }


def _ambil_unggahan_terpilih(request, surat=None):
    """Validasi unggahan_ids dari POST. Kembalikan (daftar_unggahan, pesan_galat)."""
    mentah = request.POST.getlist("unggahan_ids")
    if not mentah:
        return [], None

    ids_valid = []
    for nilai in mentah:
        try:
            ids_valid.append(uuid.UUID(str(nilai)))
        except (ValueError, TypeError, AttributeError):
            return [], "Lampiran tidak valid atau bukan milik Anda."

    baris = {
        u.pk: u
        for u in UnggahanSementara.objects.filter(pk__in=ids_valid, pengguna=request.user)
    }
    if len(baris) != len(set(ids_valid)):
        return [], "Lampiran tidak valid atau bukan milik Anda."

    diterima = []
    for uid in dict.fromkeys(ids_valid):
        u = baris[uid]
        if u.status == StatusUnggahan.DITOLAK:
            continue
        if u.status == StatusUnggahan.MENGUNGGAH:
            return [], "Masih ada lampiran yang belum selesai diunggah."
        diterima.append(u)

    total = sum(u.ukuran_diklaim for u in diterima)
    if surat is not None:
        total += sum(l.ukuran for l in surat.lampiran.all())
    if total > int(settings.LAMPIRAN_MAKS_TOTAL_BYTES):
        return [], "Total lampiran melebihi batas 1 GB per surat."

    diterima.sort(key=lambda u: (u.dibuat_pada, str(u.pk)))
    return diterima, None


def _catat_unggah_lampiran(request, surat, lampiran, user) -> None:
    log_dari_request(
        request,
        JenisAktivitas.UNGGAH_LAMPIRAN,
        objek_tipe="lampiran",
        objek_id=str(lampiran.pk),
        objek_label=surat.nomor_surat,
        ringkasan=(
            f"{format_ukuran(lampiran.ukuran)} {lampiran.ekstensi.upper() or 'BERKAS'}"
            f" • Status: {label_status(lampiran.status_scan)}"
        ),
    )


@peran_wajib(Role.ADMIN, Role.PETUGAS)
def tambah(request):
    if request.method == "POST":
        form = SuratForm(request.POST, user=request.user)
        terpilih, galat = _ambil_unggahan_terpilih(request)
        if galat:
            form.add_error(None, galat)
        if form.is_valid() and not galat:
            with transaction.atomic():
                surat = form.save(commit=False)
                surat.created_by = request.user
                surat.updated_by = request.user
                surat.save()
                log_dari_request(
                    request,
                    JenisAktivitas.TAMBAH_SURAT,
                    objek_tipe="surat",
                    objek_id=str(surat.pk),
                    objek_label=surat.nomor_surat,
                    ringkasan=(
                        f"Sumber: {label_sumber(surat.sumber)} • Akses: {label_akses(surat.tingkat_akses)}"
                    ),
                )
                for u in terpilih:
                    lampiran = layanan_unggahan.konversi_ke_lampiran(u, surat, request.user)
                    _catat_unggah_lampiran(request, surat, lampiran, request.user)
            messages.success(request, "Surat berhasil disimpan.")
            return redirect("arsip:detail", pk=surat.pk)
    else:
        hari_ini = timezone.localdate()
        form = SuratForm(
            user=request.user,
            initial={
                "tanggal_surat": hari_ini,
                "tanggal_diterima": hari_ini,
                "sumber": "email",
                "tingkat_akses": TingkatAkses.UMUM,
            },
        )
    return render(request, "arsip/surat_form.html", _konteks_form(request, form, None))


@peran_wajib(Role.ADMIN)
def ubah(request, pk):
    surat = get_object_or_404(Surat, pk=pk)
    if request.method == "POST":
        form = SuratForm(request.POST, instance=surat, user=request.user)
        terpilih, galat = _ambil_unggahan_terpilih(request, surat=surat)
        if galat:
            form.add_error(None, galat)
        if form.is_valid() and not galat:
            with transaction.atomic():
                surat = form.save(commit=False)
                surat.updated_by = request.user
                surat.save()
                log_dari_request(
                    request,
                    JenisAktivitas.UBAH_SURAT,
                    objek_tipe="surat",
                    objek_id=str(surat.pk),
                    objek_label=surat.nomor_surat,
                    ringkasan=(
                        f"Sumber: {label_sumber(surat.sumber)} • Akses: {label_akses(surat.tingkat_akses)}"
                    ),
                )
                for u in terpilih:
                    lampiran = layanan_unggahan.konversi_ke_lampiran(u, surat, request.user)
                    _catat_unggah_lampiran(request, surat, lampiran, request.user)
            messages.success(request, "Perubahan surat berhasil disimpan.")
            return redirect("arsip:detail", pk=surat.pk)
    else:
        form = SuratForm(instance=surat, user=request.user)
    return render(request, "arsip/surat_form.html", _konteks_form(request, form, surat))


@peran_wajib(Role.ADMIN)
@require_POST
def hapus_lampiran(request, pk):
    lampiran = get_object_or_404(Lampiran.objects.select_related("surat"), pk=pk)
    surat = lampiran.surat
    nama = lampiran.nama_asli
    try:
        if lampiran.file and lampiran.file.storage.exists(lampiran.file.name):
            lampiran.file.storage.delete(lampiran.file.name)
    except OSError:
        pass
    lampiran.delete()
    log_dari_request(
        request,
        JenisAktivitas.HAPUS_LAMPIRAN,
        objek_tipe="lampiran",
        objek_id=str(pk),
        objek_label=surat.nomor_surat,
        ringkasan=f"{nama} dihapus",
    )
    messages.success(request, "Lampiran dihapus.")
    return redirect("arsip:ubah", pk=surat.pk)
