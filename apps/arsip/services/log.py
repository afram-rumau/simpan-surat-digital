"""Layanan pencatatan log aktivitas (append-only)."""
import ipaddress

from apps.arsip.models import ActivityLog, JenisAktivitas


def ip_klien(request) -> str | None:
    """Ambil IP klien: entri pertama X-Forwarded-For yang valid, atau REMOTE_ADDR."""
    kandidat = []
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        kandidat.extend([bagian.strip() for bagian in xff.split(",")])
    remote = request.META.get("REMOTE_ADDR", "")
    if remote:
        kandidat.append(remote.strip())
    for ip in kandidat:
        try:
            return str(ipaddress.ip_address(ip))
        except ValueError:
            continue
    return None


def catat_aktivitas(
    user,
    jenis: str,
    *,
    objek_tipe: str = "",
    objek_id: str = "",
    objek_label: str = "",
    ringkasan: str = "",
    ip: str | None = None,
) -> ActivityLog:
    """Buat satu baris log; menyimpan snapshot pengguna pada saat kejadian."""
    return ActivityLog.objects.create(
        user=user if getattr(user, "pk", None) else None,
        username_snapshot=getattr(user, "username", "") or "",
        nama_snapshot=getattr(user, "nama_lengkap", "") or "",
        peran_snapshot=getattr(user, "role", "") or "",
        jenis=jenis,
        objek_tipe=(objek_tipe or "")[:40],
        objek_id=(objek_id or "")[:64],
        objek_label=(objek_label or "")[:255],
        ringkasan=(ringkasan or "")[:500],
        ip_address=ip,
    )


def log_dari_request(request, jenis: str, **kwargs) -> ActivityLog:
    user = getattr(request, "user", None)
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    kwargs.setdefault("ip", ip_klien(request))
    return catat_aktivitas(user, jenis, **kwargs)


__all__ = ["catat_aktivitas", "log_dari_request", "ip_klien", "JenisAktivitas"]
