"""Formulir pengaturan & branding."""
from django import forms

from apps.core.models import Pengaturan

MAKS_LOGO_BYTES = 2 * 1024 * 1024


class PengaturanBrandingForm(forms.ModelForm):
    class Meta:
        model = Pengaturan
        fields = [
            "nama_aplikasi",
            "logo_vertikal",
            "logo_horizontal",
            "warna_primary",
            "warna_accent",
            "warna_surface",
        ]
        labels = {
            "nama_aplikasi": "Nama Aplikasi",
            "logo_vertikal": "Logo Vertikal (Halaman Login)",
            "logo_horizontal": "Logo Horizontal (Header & Sidebar)",
            "warna_primary": "Primary Navy",
            "warna_accent": "Hermon Gold",
            "warna_surface": "Surface White",
        }
        widgets = {
            "nama_aplikasi": forms.TextInput(attrs={"class": "input"}),
            "warna_primary": forms.TextInput(
                attrs={"class": "input font-mono", "maxlength": 7, "placeholder": "#0E2841"}
            ),
            "warna_accent": forms.TextInput(
                attrs={"class": "input font-mono", "maxlength": 7, "placeholder": "#FFD100"}
            ),
            "warna_surface": forms.TextInput(
                attrs={"class": "input font-mono", "maxlength": 7, "placeholder": "#FFFFFF"}
            ),
        }

    def clean_nama_aplikasi(self):
        nama = (self.cleaned_data.get("nama_aplikasi") or "").strip()
        if not nama:
            raise forms.ValidationError("Nama aplikasi wajib diisi.")
        return nama

    def _bersihkan_logo(self, nama_field):
        berkas = self.cleaned_data.get(nama_field)
        if not berkas:
            return berkas
        if getattr(berkas, "size", 0) > MAKS_LOGO_BYTES:
            raise forms.ValidationError("Ukuran logo maksimal 2 MB.")
        return berkas

    def clean_logo_vertikal(self):
        return self._bersihkan_logo("logo_vertikal")

    def clean_logo_horizontal(self):
        return self._bersihkan_logo("logo_horizontal")


class PengaturanGoogleForm(forms.Form):
    google_login_aktif = forms.BooleanField(
        required=False,
        label="Aktifkan Masuk dengan Google",
    )
