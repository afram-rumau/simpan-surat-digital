"""Pengaturan & Branding — khusus Administrator."""
import shutil
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.accounts.models import Role
from apps.accounts.permissions import peran_wajib
from apps.arsip.models import JenisAktivitas, Lampiran, UnggahanSementara
from apps.arsip.services.log import log_dari_request
from apps.arsip.services.scan import status_pemindai
from apps.core.forms import PengaturanBrandingForm, PengaturanGoogleForm
from apps.core.models import Pengaturan


def _info_disk() -> dict:
    kandidat = [
        Path(settings.PRIVATE_STORAGE_ROOT),
        Path(settings.BRANDING_STORAGE_ROOT),
        Path(settings.BASE_DIR),
    ]
    for path in kandidat:
        ada = path if path.exists() else next((p for p in path.parents if p.exists()), None)
        if ada is None:
            continue
        try:
            pakai = shutil.disk_usage(str(ada))
        except OSError:
            continue
        persen = (pakai.used / pakai.total * 100.0) if pakai.total else 0.0
        return {"total": pakai.total, "terpakai": pakai.used, "persen": persen}
    return {"total": 0, "terpakai": 0, "persen": 0.0}


@peran_wajib(Role.ADMIN)
def pengaturan(request):
    instance = Pengaturan.load()
    form_branding = PengaturanBrandingForm(instance=instance)
    form_google = PengaturanGoogleForm(initial={"google_login_aktif": instance.google_login_aktif})

    if request.method == "POST":
        bagian = request.POST.get("bagian", "")
        if bagian == "branding":
            form_branding = PengaturanBrandingForm(request.POST, request.FILES, instance=instance)
            if form_branding.is_valid():
                obj = form_branding.save(commit=False)
                obj.pk = 1
                obj.updated_by = request.user
                obj.save()
                log_dari_request(
                    request,
                    JenisAktivitas.UBAH_BRANDING,
                    objek_tipe="pengaturan",
                    objek_id="1",
                    objek_label="Branding",
                    ringkasan="Branding diperbarui",
                )
                messages.success(request, "Branding berhasil disimpan.")
                return redirect("arsip:pengaturan")
        elif bagian == "google":
            form_google = PengaturanGoogleForm(request.POST)
            if form_google.is_valid():
                aktif = form_google.cleaned_data["google_login_aktif"]
                if aktif and not (settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET):
                    form_google.add_error(
                        None,
                        "Kredensial Google (GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET) belum diisi di .env.",
                    )
                else:
                    instance.google_login_aktif = aktif
                    instance.updated_by = request.user
                    instance.save()
                    log_dari_request(
                        request,
                        JenisAktivitas.UBAH_PENGATURAN,
                        objek_tipe="pengaturan",
                        objek_id="1",
                        objek_label="Masuk dengan Google",
                        ringkasan=f"Masuk dengan Google: {'aktif' if aktif else 'nonaktif'}",
                    )
                    messages.success(request, "Pengaturan login Google berhasil disimpan.")
                    return redirect("arsip:pengaturan")

    konteks = {
        "branding_form": form_branding,
        "google_form": form_google,
        "google_terkonfigurasi": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
        "google_redirect_uri": request.build_absolute_uri(reverse("accounts:google_callback")),
        "pemindai": status_pemindai(),
        "disk": _info_disk(),
        "jumlah_karantina": Lampiran.objects.filter(status_scan__in=["menunggu", "memindai"]).count(),
        "jumlah_unggahan_karantina": UnggahanSementara.objects.filter(
            status__in=["menunggu", "memindai"]
        ).count(),
    }
    return render(request, "arsip/pengaturan.html", konteks)
