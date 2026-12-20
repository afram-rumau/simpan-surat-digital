from django.db import connection
from django.http import JsonResponse
from django.utils import timezone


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
