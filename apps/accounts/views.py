"""View autentikasi: login, logout, dan Google OAuth."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts import keamanan
from apps.accounts.forms import LoginForm
from apps.accounts import google as layanan_google
from apps.accounts.permissions import url_beranda
from apps.arsip.models import JenisAktivitas
from apps.arsip.services.log import catat_aktivitas, ip_klien, log_dari_request
from apps.core.models import Pengaturan


def masuk(request):
    if request.user.is_authenticated:
        return redirect(url_beranda(request.user))

    form = LoginForm(request.POST or None)
    if request.method == "POST":
        identifier = (request.POST.get("identifier") or "").strip()
        ip = ip_klien(request)

        if keamanan.login_diblokir(identifier, ip):
            form.add_error(None, "Terlalu banyak percobaan masuk. Coba lagi beberapa menit lagi.")
            catat_aktivitas(
                None,
                JenisAktivitas.LOGIN_GAGAL,
                objek_tipe="login",
                objek_label=identifier,
                ringkasan="Diblokir sementara",
                ip=ip,
            )
        elif form.is_valid():
            password = form.cleaned_data["password"]
            user = authenticate(request, username=identifier, password=password)
            if user is None:
                keamanan.catat_gagal_login(identifier, ip)
                catat_aktivitas(
                    None,
                    JenisAktivitas.LOGIN_GAGAL,
                    objek_tipe="login",
                    objek_label=identifier,
                    ringkasan="Kata sandi salah",
                    ip=ip,
                )
                form.add_error(None, "Username/email atau kata sandi salah.")
            else:
                keamanan.bersihkan_gagal_login(identifier, ip)
                login(request, user)
                catat_aktivitas(
                    user,
                    JenisAktivitas.LOGIN_SUKSES,
                    objek_tipe="login",
                    objek_label=user.username,
                    ringkasan="Masuk dengan kata sandi",
                    ip=ip,
                )
                berikut = request.POST.get("next") or request.GET.get("next")
                if berikut and url_has_allowed_host_and_scheme(
                    berikut,
                    allowed_hosts={request.get_host()},
                    require_https=request.is_secure(),
                ):
                    return redirect(berikut)
                return redirect(url_beranda(user))

    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


@require_POST
def keluar(request):
    if request.user.is_authenticated:
        log_dari_request(request, JenisAktivitas.LOGOUT, objek_tipe="login", objek_label=request.user.username)
    logout(request)
    return redirect("accounts:masuk")


def google_mulai(request):
    pengaturan = Pengaturan.load()
    if not pengaturan.google_siap:
        raise Http404("Masuk dengan Google tidak diaktifkan.")
    return HttpResponseRedirect(layanan_google.url_otorisasi_google(request, settings.GOOGLE_CLIENT_ID))


def google_callback(request):
    pengaturan = Pengaturan.load()
    if not pengaturan.google_siap:
        raise Http404("Masuk dengan Google tidak diaktifkan.")

    ip = ip_klien(request)
    try:
        userinfo = layanan_google.tukar_kode_google(request)
        user = layanan_google.selesai_login_google(request, userinfo)
    except layanan_google.GoogleDitolak as exc:
        catat_aktivitas(
            None,
            JenisAktivitas.LOGIN_GAGAL,
            objek_tipe="login",
            objek_label="google",
            ringkasan=exc.pesan,
            ip=ip,
        )
        messages.error(request, exc.pesan)
        return redirect("accounts:masuk")

    login(request, user, backend="apps.accounts.backends.EmailOrUsernameBackend")
    catat_aktivitas(
        user,
        JenisAktivitas.LOGIN_GOOGLE,
        objek_tipe="login",
        objek_label=user.username,
        ringkasan="Masuk via Google",
        ip=ip,
    )
    return redirect(url_beranda(user))
