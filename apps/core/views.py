from django.db import connection
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.utils import timezone

from apps.core.models import Pengaturan

_TIPE_LOGO = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
}


def branding_logo(request, jenis):
    """Menyajikan logo branding yang diunggah Administrator (publik, cache singkat)."""
    pengaturan = Pengaturan.load()
    berkas = {
        "vertikal": pengaturan.logo_vertikal,
        "horizontal": pengaturan.logo_horizontal,
    }.get(jenis)
    if not berkas or not getattr(berkas, "name", ""):
        raise Http404("Logo belum diunggah.")
    try:
        ada = berkas.storage.exists(berkas.name)
    except Exception:
        ada = False
    if not ada:
        raise Http404("Berkas logo tidak ditemukan.")
    ekstensi = berkas.name.rsplit(".", 1)[-1].lower() if "." in berkas.name else "png"
    respons = FileResponse(
        berkas.open("rb"), content_type=_TIPE_LOGO.get(ekstensi, "application/octet-stream")
    )
    respons["Cache-Control"] = "public, max-age=300"
    return respons


def galat_403(request, exception=None):
    return render(request, "403.html", status=403)


def galat_404(request, exception=None):
    return render(request, "404.html", status=404)


def galat_500(request):
    return render(request, "500.html", status=500)


def healthz(request):
    """Endpoint kesehatan untuk monitoring (tanpa data sensitif)."""
    try:
        with connection.cursor() as kursor:
            kursor.execute("SELECT 1")
        db_ok = True
    except Exception:  # pragma: no cover - diuji lewat mock
        db_ok = False

    data = {
        "status": "ok" if db_ok else "error",
        "db": "ok" if db_ok else "error",
        "waktu": timezone.now().isoformat(),
    }
    return JsonResponse(data, status=200 if db_ok else 503)
