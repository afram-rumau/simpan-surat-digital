"""View daftar, detail, formulir, unduh/pratinjau, dan soft delete surat."""
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST

from apps.accounts.models import Role
from apps.accounts.permissions import peran_wajib
from apps.arsip.akses import boleh_tambah_surat, boleh_ubah_surat, boleh_lihat_surat, surat_terlihat_qs
from apps.arsip.forms import FilterSuratForm
from apps.arsip.konstanta import TIPE_PRATINJAU_INLINE, label_status, nama_berkas_aman
from apps.arsip.models import JenisAktivitas, Lampiran, Surat, TingkatAkses
from apps.arsip.services.log import log_dari_request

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
