from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone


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
