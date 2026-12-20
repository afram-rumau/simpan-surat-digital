"""Dekorator peran dan pengalihan beranda berdasarkan peran."""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def url_beranda(user) -> str:
    """Halaman awal sesuai peran (path tetap; direferensikan sebagai arsip:daftar / arsip:dashboard)."""
    if getattr(user, "is_pengguna", False):
        return "/surat/"
    return "/dashboard/"


def peran_wajib(*peran: str):
    """Batasi view hanya untuk peran tertentu; anonim diarahkan ke login, peran salah 403."""

    def dekorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.role not in peran:
                raise PermissionDenied("Anda tidak memiliki akses ke halaman ini.")
            return view(request, *args, **kwargs)

        return wrapper

    return dekorator
