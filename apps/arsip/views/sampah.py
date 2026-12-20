"""Kotak Sampah (soft delete) dan pemulihan surat — khusus Administrator."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import Role
from apps.accounts.permissions import peran_wajib
from apps.arsip.models import JenisAktivitas, Surat
from apps.arsip.services.log import log_dari_request

PER_VALID = ("10", "25", "50")


@peran_wajib(Role.ADMIN)
def sampah(request):
    qs = (
        Surat.all_objects.filter(deleted_at__isnull=False)
        .select_related("deleted_by")
        .order_by("-deleted_at", "-id")
    )
    per = request.GET.get("per", "10")
    if per not in PER_VALID:
        per = "10"
    paginator = Paginator(qs, int(per))
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "arsip/sampah.html",
        {
            "page_obj": page_obj,
            "total": paginator.count,
            "mulai": page_obj.start_index(),
            "akhir": page_obj.end_index(),
            "per": per,
            "querystring": params.urlencode(),
        },
    )


@peran_wajib(Role.ADMIN)
@require_POST
def pulihkan(request, pk):
    surat = get_object_or_404(Surat.all_objects, pk=pk, deleted_at__isnull=False)
    surat.pulihkan()
    log_dari_request(
        request,
        JenisAktivitas.PULIHKAN_SURAT,
        objek_tipe="surat",
        objek_id=str(surat.pk),
        objek_label=surat.nomor_surat,
        ringkasan="Dipulihkan dari Kotak Sampah",
    )
    messages.success(request, "Surat berhasil dipulihkan.")
    return redirect("arsip:sampah")
