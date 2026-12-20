"""View autentikasi: login, logout, dan Google OAuth."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import get_random_string
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts import keamanan
from apps.accounts.forms import LoginForm, PenggunaTambahForm, PenggunaUbahForm
from apps.accounts import google as layanan_google
from apps.accounts.models import Role, User
from apps.accounts.permissions import peran_wajib, url_beranda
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


# ---------------------------------------------------------------------------
# Manajemen Pengguna & Peran (khusus Administrator)
# ---------------------------------------------------------------------------
PER_VALID = ("10", "25", "50")


def _ada_admin_aktif_lain(kecuali_pk) -> bool:
    return (
        User.objects.filter(role=Role.ADMIN, is_active=True)
        .exclude(pk=kecuali_pk)
        .exists()
    )


@peran_wajib(Role.ADMIN)
def pengguna_daftar(request):
    q = (request.GET.get("q") or "").strip()
    peran = request.GET.get("peran", "")
    status = request.GET.get("status", "")
    qs = User.objects.all().order_by("role", "nama_lengkap", "username")
    if q:
        qs = qs.filter(
            Q(nama_lengkap__icontains=q) | Q(username__icontains=q) | Q(email__icontains=q)
        )
    if peran in Role.values:
        qs = qs.filter(role=peran)
    if status == "aktif":
        qs = qs.filter(is_active=True)
    elif status == "nonaktif":
        qs = qs.filter(is_active=False)

    per = request.GET.get("per", "10")
    if per not in PER_VALID:
        per = "10"
    paginator = Paginator(qs, int(per))
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "accounts/pengguna_daftar.html",
        {
            "page_obj": page_obj,
            "total": paginator.count,
            "mulai": page_obj.start_index(),
            "akhir": page_obj.end_index(),
            "querystring": params.urlencode(),
            "per": per,
            "q": q,
            "peran_terpilih": peran,
            "status_terpilih": status,
            "pilihan_peran": Role.choices,
        },
    )


@peran_wajib(Role.ADMIN)
def pengguna_tambah(request):
    if request.method == "POST":
        form = PenggunaTambahForm(request.POST)
        if form.is_valid():
            user = form.save()
            log_dari_request(
                request,
                JenisAktivitas.TAMBAH_PENGGUNA,
                objek_tipe="pengguna",
                objek_id=str(user.pk),
                objek_label=user.username,
                ringkasan=f"Peran: {user.peran_label}",
            )
            messages.success(request, f"Pengguna {user.nama_tampil} berhasil ditambahkan.")
            return redirect("accounts:pengguna_daftar")
    else:
        form = PenggunaTambahForm()
    return render(
        request,
        "accounts/pengguna_form.html",
        {"form": form, "pengguna": None, "judul": "Tambah Pengguna"},
    )


@peran_wajib(Role.ADMIN)
def pengguna_ubah(request, pk):
    target = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        form = PenggunaUbahForm(request.POST, instance=target, pengguna_saat_ini=request.user)
        if form.is_valid():
            user = form.save()
            log_dari_request(
                request,
                JenisAktivitas.UBAH_PENGGUNA,
                objek_tipe="pengguna",
                objek_id=str(user.pk),
                objek_label=user.username,
                ringkasan=(
                    f"Peran: {user.peran_label} • Status: "
                    f"{'Aktif' if user.is_active else 'Nonaktif'}"
                ),
            )
            messages.success(request, f"Data pengguna {user.nama_tampil} berhasil diperbarui.")
            return redirect("accounts:pengguna_daftar")
    else:
        form = PenggunaUbahForm(instance=target, pengguna_saat_ini=request.user)
    return render(
        request,
        "accounts/pengguna_form.html",
        {"form": form, "pengguna": target, "judul": "Ubah Pengguna"},
    )


@peran_wajib(Role.ADMIN)
@require_POST
def pengguna_reset(request, pk):
    target = get_object_or_404(User, pk=pk)
    sandi = get_random_string(12)
    target.set_password(sandi)
    target.save(update_fields=["password"])
    log_dari_request(
        request,
        JenisAktivitas.RESET_SANDI,
        objek_tipe="pengguna",
        objek_id=str(target.pk),
        objek_label=target.username,
        ringkasan="Kata sandi direset oleh Administrator",
    )
    messages.success(
        request,
        f"Kata sandi sementara untuk {target.nama_tampil}: {sandi} — catat sekarang, tidak ditampilkan lagi.",
    )
    return redirect("accounts:pengguna_daftar")


@peran_wajib(Role.ADMIN)
@require_POST
def pengguna_toggle(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, "Anda tidak dapat menonaktifkan akun sendiri.")
        return redirect("accounts:pengguna_daftar")
    if target.is_active and target.role == Role.ADMIN and not _ada_admin_aktif_lain(target.pk):
        messages.error(request, "Harus ada minimal satu Administrator aktif.")
        return redirect("accounts:pengguna_daftar")

    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    status_baru = "diaktifkan" if target.is_active else "dinonaktifkan"
    log_dari_request(
        request,
        JenisAktivitas.UBAH_PENGGUNA,
        objek_tipe="pengguna",
        objek_id=str(target.pk),
        objek_label=target.username,
        ringkasan=f"Akun {status_baru}",
    )
    messages.success(request, f"Akun {target.nama_tampil} {status_baru}.")
    return redirect("accounts:pengguna_daftar")
