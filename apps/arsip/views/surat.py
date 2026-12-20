"""View daftar, detail, formulir, unduh/pratinjau, dan soft delete surat."""
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render

from apps.arsip.akses import boleh_tambah_surat, surat_terlihat_qs
from apps.arsip.forms import FilterSuratForm
from apps.arsip.models import Surat

PER_VALID = ("10", "25", "50")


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
