"""API JSON unggah bertahap (chunked) untuk formulir surat."""
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_POST

from apps.arsip.models import UnggahanSementara
from apps.arsip.services import unggahan as layanan
from apps.arsip.services.unggahan import ValidasiUnggahan


def _galat(pesan: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": pesan}, status=status)


def _muatan(u: UnggahanSementara) -> dict:
    return {
        "id": str(u.id),
        "nama": u.nama_asli,
        "ukuran": u.ukuran_diklaim,
        "status": u.status,
        "alasan": u.alasan_ditolak,
    }


def _milik_pengguna(request, pk) -> UnggahanSementara:
    return get_object_or_404(UnggahanSementara, pk=pk, pengguna=request.user)


@login_required
@require_POST
def mulai(request):
    try:
        data = json.loads((request.body or b"{}").decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return _galat("Permintaan tidak valid.")
    try:
        u = layanan.mulai_unggahan(request.user, data.get("nama", ""), data.get("ukuran"))
    except ValidasiUnggahan as exc:
        return _galat(str(exc))
    return JsonResponse(
        {
            "id": str(u.id),
            "status": u.status,
            "chunk_max": int(settings.UPLOAD_CHUNK_MAX_BYTES),
        },
        status=201,
    )


@login_required
@require_POST
def potongan(request, pk):
    u = _milik_pengguna(request, pk)
    try:
        offset = int(request.GET.get("offset", "-1"))
    except (TypeError, ValueError):
        return _galat("Offset tidak valid.")
    data = request.body
    try:
        diterima = layanan.simpan_potongan(u, offset, data)
    except ValidasiUnggahan as exc:
        return _galat(str(exc))
    return JsonResponse({"diterima": diterima})


@login_required
@require_POST
def selesai(request, pk):
    u = _milik_pengguna(request, pk)
    try:
        u = layanan.selesaikan_unggahan(u)
    except ValidasiUnggahan as exc:
        return _galat(str(exc))
    return JsonResponse(_muatan(u))


@login_required
@require_GET
def status(request, pk):
    u = _milik_pengguna(request, pk)
    return JsonResponse(_muatan(u))


@login_required
@require_POST
def batal(request, pk):
    u = _milik_pengguna(request, pk)
    layanan.batalkan_unggahan(u)
    return HttpResponse(status=204)
