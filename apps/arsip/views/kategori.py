"""Manajemen Kategori — khusus Administrator."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import Role
from apps.accounts.permissions import peran_wajib
from apps.arsip.forms import KategoriForm
from apps.arsip.models import JenisAktivitas, Kategori, Surat
from apps.arsip.services.log import log_dari_request


@peran_wajib(Role.ADMIN)
def kategori_daftar(request):
    q = (request.GET.get("q") or "").strip()
    qs = (
        Kategori.objects.annotate(
            jumlah_surat=Count("surat", filter=Q(surat__deleted_at__isnull=True))
        )
        .order_by("nama")
    )
    if q:
        qs = qs.filter(Q(nama__icontains=q) | Q(deskripsi__icontains=q))
    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "arsip/kategori_daftar.html",
        {
            "page_obj": page_obj,
            "total": paginator.count,
            "q": q,
            "querystring": params.urlencode(),
        },
    )


@peran_wajib(Role.ADMIN)
def kategori_tambah(request):
    if request.method == "POST":
        form = KategoriForm(request.POST)
        if form.is_valid():
            kategori = form.save()
            log_dari_request(
                request,
                JenisAktivitas.TAMBAH_KATEGORI,
                objek_tipe="kategori",
                objek_id=str(kategori.pk),
                objek_label=kategori.nama,
                ringkasan="Kategori dibuat",
            )
            messages.success(request, "Kategori berhasil ditambahkan.")
            return redirect("arsip:kategori_daftar")
    else:
        form = KategoriForm()
    return render(request, "arsip/kategori_form.html", {"form": form, "kategori": None})


@peran_wajib(Role.ADMIN)
def kategori_ubah(request, pk):
    kategori = get_object_or_404(Kategori, pk=pk)
    if request.method == "POST":
        form = KategoriForm(request.POST, instance=kategori)
        if form.is_valid():
            kategori = form.save()
            log_dari_request(
                request,
                JenisAktivitas.UBAH_KATEGORI,
                objek_tipe="kategori",
                objek_id=str(kategori.pk),
                objek_label=kategori.nama,
                ringkasan="Kategori diperbarui",
            )
            messages.success(request, "Kategori berhasil diperbarui.")
            return redirect("arsip:kategori_daftar")
    else:
        form = KategoriForm(instance=kategori)
    return render(request, "arsip/kategori_form.html", {"form": form, "kategori": kategori})


@peran_wajib(Role.ADMIN)
def kategori_hapus(request, pk):
    from django.views.decorators.http import require_POST

    return _kategori_hapus(request, pk)


@peran_wajib(Role.ADMIN)
def _kategori_hapus(request, pk):
    kategori = get_object_or_404(Kategori, pk=pk)
    if request.method != "POST":
        return redirect("arsip:kategori_daftar")
    if Surat.all_objects.filter(kategori=kategori).exists():
        messages.error(request, "Kategori tidak dapat dihapus karena masih dipakai oleh surat.")
        return redirect("arsip:kategori_daftar")
    nama = kategori.nama
    pk_lama = kategori.pk
    kategori.delete()
    log_dari_request(
        request,
        JenisAktivitas.HAPUS_KATEGORI,
        objek_tipe="kategori",
        objek_id=str(pk_lama),
        objek_label=nama,
        ringkasan="Kategori dihapus",
    )
    messages.success(request, "Kategori dihapus.")
    return redirect("arsip:kategori_daftar")
