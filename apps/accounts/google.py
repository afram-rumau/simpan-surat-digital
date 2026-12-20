"""Google OAuth 2.0 (Authorization Code + PKCE) tanpa dependensi SDK berat."""
import base64
import hashlib
import secrets
from urllib.parse import urlencode

import requests
from django.urls import reverse

from apps.accounts.models import User

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

PESAN_TIDAK_TERDAFTAR = "Akun Google ini belum terdaftar atau nonaktif. Hubungi Administrator."
PESAN_BELUM_VERIFIKASI = "Email Google belum terverifikasi."


class GoogleDitolak(Exception):
    def __init__(self, pesan: str):
        super().__init__(pesan)
        self.pesan = pesan


def redirect_uri_google(request) -> str:
    return request.build_absolute_uri(reverse("accounts:google_callback"))


def buat_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    return verifier, challenge


def url_otorisasi_google(request, client_id: str) -> str:
    state = secrets.token_urlsafe(32)
    verifier, challenge = buat_pkce()
    request.session["google_state"] = state
    request.session["google_code_verifier"] = verifier
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri_google(request),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "access_type": "online",
        "prompt": "select_account",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def tukar_kode_google(request) -> dict:
    """Tukar authorization code menjadi userinfo Google; lempar GoogleDitolak bila gagal."""
    from django.conf import settings

    if request.GET.get("error"):
        raise GoogleDitolak("Masuk dengan Google dibatalkan.")

    state = request.GET.get("state", "")
    state_tersimpan = request.session.pop("google_state", None)
    verifier = request.session.pop("google_code_verifier", None)
    if not state or not state_tersimpan or not secrets.compare_digest(state, state_tersimpan):
        raise GoogleDitolak("Sesi login Google tidak valid. Silakan coba lagi.")

    code = request.GET.get("code", "")
    if not code:
        raise GoogleDitolak("Kode otorisasi Google tidak ditemukan.")

    data_token = {
        "code": code,
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "redirect_uri": redirect_uri_google(request),
        "grant_type": "authorization_code",
    }
    if verifier:
        data_token["code_verifier"] = verifier

    try:
        respons = requests.post(TOKEN_URL, data=data_token, timeout=15)
        if respons.status_code != 200:
            raise GoogleDitolak("Gagal memverifikasi login Google. Silakan coba lagi.")
        token = respons.json()
        userinfo = token.get("userinfo")
        if not isinstance(userinfo, dict):
            access_token = token.get("access_token", "")
            if not access_token:
                raise GoogleDitolak("Google tidak mengembalikan token akses.")
            profil = requests.get(
                USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=15,
            )
            if profil.status_code != 200:
                raise GoogleDitolak("Gagal mengambil profil akun Google.")
            userinfo = profil.json()
    except requests.RequestException as exc:
        raise GoogleDitolak("Tidak dapat menghubungi layanan Google. Coba lagi nanti.") from exc

    if not isinstance(userinfo, dict):
        raise GoogleDitolak("Respons Google tidak valid.")
    return userinfo


def selesai_login_google(request, userinfo: dict) -> User:
    """Cocokkan userinfo Google dengan akun aktif terdaftar (tanpa auto-registrasi)."""
    email = (userinfo.get("email") or "").strip().lower()
    terverifikasi = userinfo.get("email_verified")
    if not email or not (terverifikasi is True or str(terverifikasi).lower() == "true"):
        raise GoogleDitolak(PESAN_BELUM_VERIFIKASI)

    sub = str(userinfo.get("sub") or "").strip()
    if not sub:
        raise GoogleDitolak("Data akun Google tidak lengkap.")

    user = User.objects.filter(email__iexact=email).first()
    if user is None or not user.is_active:
        raise GoogleDitolak(PESAN_TIDAK_TERDAFTAR)

    if user.google_sub and user.google_sub != sub:
        raise GoogleDitolak(
            "Akun Google ini tertaut ke pengguna lain. Hubungi Administrator."
        )
    if not user.google_sub:
        user.google_sub = sub
        user.save(update_fields=["google_sub"])
    return user
