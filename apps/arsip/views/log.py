"""Halaman Log Aktivitas (read-only, append-only) — khusus Administrator."""
from datetime import date, datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.accounts.permissions import peran_wajib
from apps.arsip.models import ActivityLog, JenisAktivitas

PER_VALID = ("25", "50", "100")


def _parse_tanggal(nilai):
    if not nilai:
        return None
    try:
        return date.fromisoformat(str(nilai).strip())
    except (ValueError, TypeError):
        return None


@peran_wajib(Role.ADMIN)
def log(request):
    q = (request.GET.get("q") or "").strip()
    jenis = request.GET.get("jenis", "")
    pengguna_id = request.GET.get("pengguna", "")
    dari = _parse_tanggal(request.GET.get("dari"))
    sampai = _parse_tanggal(request.GET.get("sampai"))
    per = request.GET.get("per", "25")
    if per not in PER_VALID:
        per = "25"

    qs = ActivityLog.objects.select_related("user").order_by("-waktu", "-id")
    if q:
        qs = qs.filter(
            Q(objek_label__icontains=q)
            | Q(ringkasan__icontains=q)
            | Q(username_snapshot__icontains=q)
            | Q(nama_snapshot__icontains=q)
        )
    if jenis in JenisAktivitas.values:
        qs = qs.filter(jenis=jenis)
    if pengguna_id:
        try:
            qs = qs.filter(user_id=int(pengguna_id))
        except (TypeError, ValueError):
            pass
    zona = timezone.get_current_timezone()
    if dari:
        qs = qs.filter(waktu__gte=timezone.make_aware(datetime.combine(dari, time.min), zona))
    if sampai:
        qs = qs.filter(
            waktu__lt=timezone.make_aware(datetime.combine(sampai + timedelta(days=1), time.min), zona)
        )

    paginator = Paginator(qs, int(per))
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "arsip/log.html",
        {
            "page_obj": page_obj,
            "total": paginator.count,
            "mulai": page_obj.start_index(),
            "akhir": page_obj.end_index(),
            "per": per,
            "querystring": params.urlencode(),
            "q": q,
            "jenis_terpilih": jenis,
            "pengguna_terpilih": str(pengguna_id or ""),
            "dari": request.GET.get("dari", ""),
            "sampai": request.GET.get("sampai", ""),
            "daftar_pengguna": User.objects.order_by("nama_lengkap", "username"),
            "pilihan_jenis": JenisAktivitas.choices,
        },
    )
