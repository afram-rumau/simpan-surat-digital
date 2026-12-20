"""View dashboard overview."""
from datetime import date

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from apps.arsip.models import ActivityLog
from apps.arsip.services.dashboard import rentang_default, statistik_dashboard


def _parse_tanggal(nilai):
    if not nilai:
        return None
    try:
        return date.fromisoformat(str(nilai).strip())
    except (ValueError, TypeError):
        return None


@login_required
def dashboard(request):
    if request.user.is_pengguna:
        return redirect("arsip:daftar")

    dari_default, sampai_default = rentang_default()
    dari = _parse_tanggal(request.GET.get("dari")) or dari_default
    sampai = _parse_tanggal(request.GET.get("sampai")) or sampai_default
    if dari > sampai:
        dari, sampai = sampai, dari

    stats = statistik_dashboard(request.user, dari, sampai)
    log_terbaru = (
        list(ActivityLog.objects.select_related("user").order_by("-waktu", "-id")[:4])
        if request.user.is_admin
        else []
    )
    return render(
        request,
        "arsip/dashboard.html",
        {"stats": stats, "dari": dari, "sampai": sampai, "log_terbaru": log_terbaru},
    )
