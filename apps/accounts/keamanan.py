"""Pembatasan percobaan login (rate limit berbasis cache)."""
import hashlib

from django.core.cache import cache

MAKS_GAGAL = 5
JENDELA_DETIK = 900


def _kunci(identifier: str, ip: str | None) -> str:
    bahan = f"{(identifier or '').strip().lower()}|{ip or ''}"
    return "login_gagal:" + hashlib.sha256(bahan.encode("utf-8")).hexdigest()[:32]


def login_diblokir(identifier: str, ip: str | None) -> bool:
    return (cache.get(_kunci(identifier, ip), 0) or 0) >= MAKS_GAGAL


def catat_gagal_login(identifier: str, ip: str | None) -> int:
    kunci = _kunci(identifier, ip)
    cache.add(kunci, 0, JENDELA_DETIK)
    try:
        return cache.incr(kunci)
    except ValueError:
        cache.set(kunci, 1, JENDELA_DETIK)
        return 1


def bersihkan_gagal_login(identifier: str, ip: str | None) -> None:
    cache.delete(_kunci(identifier, ip))
