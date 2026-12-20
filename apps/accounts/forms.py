"""Formulir autentikasi & manajemen pengguna."""
from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError

from apps.accounts.models import Role, User


class LoginForm(forms.Form):
    identifier = forms.CharField(
        max_length=254,
        label="Username / Email",
        widget=forms.TextInput(
            attrs={
                "class": "input",
                "placeholder": "nama@stkip-hermon.ac.id",
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "class": "input pr-11",
                "placeholder": "Masukkan kata sandi",
                "autocomplete": "current-password",
                "id": "password-input",
            }
        ),
    )


class PenggunaTambahForm(forms.ModelForm):
    kata_sandi = forms.CharField(
        label="Kata Sandi",
        min_length=8,
        widget=forms.PasswordInput(
            attrs={
                "class": "input",
                "placeholder": "Minimal 8 karakter",
                "autocomplete": "new-password",
            }
        ),
        help_text="Minimal 8 karakter.",
    )

    class Meta:
        model = User
        fields = ["nama_lengkap", "username", "email", "role", "is_active"]
        labels = {
            "nama_lengkap": "Nama Lengkap",
            "username": "Username",
            "email": "Email",
            "role": "Peran",
            "is_active": "Aktif",
        }
        widgets = {
            "nama_lengkap": forms.TextInput(
                attrs={"class": "input", "placeholder": "Nama lengkap pengguna", "autofocus": True}
            ),
            "username": forms.TextInput(attrs={"class": "input", "placeholder": "contoh: s.rahmawati"}),
            "email": forms.EmailInput(attrs={"class": "input", "placeholder": "nama@stkip-hermon.ac.id"}),
            "role": forms.Select(attrs={"class": "input pr-8"}),
            "is_active": forms.CheckboxInput(attrs={"class": "h-4 w-4 accent-primary"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.fields["is_active"].initial = True

    def clean_kata_sandi(self):
        sandi = self.cleaned_data.get("kata_sandi") or ""
        password_validation.validate_password(sandi, self.instance)
        return sandi

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["kata_sandi"])
        if commit:
            user.save()
        return user


class PenggunaUbahForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["nama_lengkap", "username", "email", "role", "is_active"]
        labels = {
            "nama_lengkap": "Nama Lengkap",
            "username": "Username",
            "email": "Email",
            "role": "Peran",
            "is_active": "Aktif",
        }
        widgets = {
            "nama_lengkap": forms.TextInput(attrs={"class": "input"}),
            "username": forms.TextInput(attrs={"class": "input"}),
            "email": forms.EmailInput(attrs={"class": "input"}),
            "role": forms.Select(attrs={"class": "input pr-8"}),
            "is_active": forms.CheckboxInput(attrs={"class": "h-4 w-4 accent-primary"}),
        }

    def __init__(self, *args, pengguna_saat_ini=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.pengguna_saat_ini = pengguna_saat_ini

    def clean(self):
        data = super().clean()
        target = self.instance
        role_baru = data.get("role")
        aktif_baru = data.get("is_active")

        if self.pengguna_saat_ini is not None and target.pk == self.pengguna_saat_ini.pk:
            if not aktif_baru:
                self.add_error("is_active", "Anda tidak dapat menonaktifkan akun sendiri.")
            if target.role == Role.ADMIN and role_baru and role_baru != Role.ADMIN:
                self.add_error("role", "Anda tidak dapat menurunkan peran Anda sendiri.")

        if target.role == Role.ADMIN and target.is_active:
            tetap_admin_aktif = role_baru == Role.ADMIN and bool(aktif_baru)
            if not tetap_admin_aktif:
                ada_lain = (
                    User.objects.filter(role=Role.ADMIN, is_active=True)
                    .exclude(pk=target.pk)
                    .exists()
                )
                if not ada_lain:
                    raise ValidationError("Harus ada minimal satu Administrator aktif.")
        return data
