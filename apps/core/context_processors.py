"""Context processor: branding aplikasi, status Google, dan jumlah surat di Kotak Sampah."""
from apps.core.models import Pengaturan


def branding(request):
    pengaturan = Pengaturan.load()
    jumlah_sampah = 0
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False) and getattr(user, "is_admin", False):
        from apps.arsip.models import Surat

        jumlah_sampah = Surat.all_objects.filter(deleted_at__isnull=False).count()
    return {
        "pengaturan": pengaturan,
        "google_siap": pengaturan.google_siap,
        "jumlah_sampah": jumlah_sampah,
    }
