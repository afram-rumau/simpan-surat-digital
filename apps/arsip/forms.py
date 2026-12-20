"""Formulir domain arsip."""
from django import forms

from apps.accounts.models import Role
from apps.arsip.akses import tingkat_terlihat
from apps.arsip.konstanta import label_akses
from apps.arsip.models import Kategori, SumberPenerimaan, Surat, TingkatAkses


class FilterSuratForm(forms.Form):
    q = forms.CharField(required=False)
    kategori = forms.ModelChoiceField(queryset=Kategori.objects.none(), required=False, empty_label="Semua Kategori")
    sumber = forms.ChoiceField(required=False, choices=[("", "Semua Sumber")] + list(SumberPenerimaan.choices))
    akses = forms.ChoiceField(required=False, choices=[("", "Semua Tingkat Akses")])
    dari = forms.DateField(required=False)
    sampai = forms.DateField(required=False)
    per = forms.ChoiceField(required=False, choices=[("10", "10"), ("25", "25"), ("50", "50")])

    def __init__(self, data=None, user=None, **kwargs):
        super().__init__(data, **kwargs)
        self.user = user
        self.fields["kategori"].queryset = Kategori.objects.order_by("nama")
        tingkat = tingkat_terlihat(user)
        self.fields["akses"].choices = [("", "Semua Tingkat Akses")] + [
            (kode, label_akses(kode)) for kode in tingkat
        ]

    def terapkan(self, qs, user):
        if self.is_valid():
            data = self.cleaned_data
            if data.get("q"):
                qs = qs.cari(data["q"])
            if data.get("kategori"):
                qs = qs.filter(kategori=data["kategori"])
            if data.get("sumber"):
                qs = qs.filter(sumber=data["sumber"])
            if data.get("akses") and data["akses"] in tingkat_terlihat(user):
                qs = qs.filter(tingkat_akses=data["akses"])
            if data.get("dari"):
                qs = qs.filter(tanggal_diterima__gte=data["dari"])
            if data.get("sampai"):
                qs = qs.filter(tanggal_diterima__lte=data["sampai"])
        return qs.order_by("-tanggal_diterima", "-id")


class SuratForm(forms.ModelForm):
    class Meta:
        model = Surat
        fields = [
            "nomor_surat",
            "kategori",
            "perihal",
            "pengirim",
            "tanggal_surat",
            "tanggal_diterima",
            "sumber",
            "tingkat_akses",
            "lokasi_fisik",
            "deskripsi",
        ]
        labels = {
            "nomor_surat": "Nomor Surat",
            "kategori": "Kategori",
            "perihal": "Perihal",
            "pengirim": "Pengirim",
            "tanggal_surat": "Tanggal Surat",
            "tanggal_diterima": "Tanggal Diterima",
            "sumber": "Sumber Penerimaan",
            "tingkat_akses": "Tingkat Akses",
            "lokasi_fisik": "Lokasi Arsip Fisik",
            "deskripsi": "Deskripsi / Catatan",
        }
        widgets = {
            "nomor_surat": forms.TextInput(
                attrs={"class": "input", "placeholder": "Contoh: 052/STKIP-HT/XII/2026"}
            ),
            "kategori": forms.Select(attrs={"class": "input pr-8"}),
            "perihal": forms.TextInput(
                attrs={"class": "input", "placeholder": "Masukkan perihal atau ringkasan isi surat"}
            ),
            "pengirim": forms.TextInput(
                attrs={"class": "input", "placeholder": "Nama instansi, lembaga, atau pengirim"}
            ),
            "tanggal_surat": forms.DateInput(attrs={"class": "input", "type": "date"}, format="%Y-%m-%d"),
            "tanggal_diterima": forms.DateInput(attrs={"class": "input", "type": "date"}, format="%Y-%m-%d"),
            "sumber": forms.RadioSelect(attrs={"class": "peer sr-only"}),
            "tingkat_akses": forms.RadioSelect(attrs={"class": "peer sr-only"}),
            "lokasi_fisik": forms.TextInput(
                attrs={"class": "input", "placeholder": "Contoh: Lemari B2 — Rak 04 — Map Hijau"}
            ),
            "deskripsi": forms.Textarea(
                attrs={
                    "class": "textarea",
                    "rows": 3,
                    "placeholder": "Tambahkan catatan disposisi atau ringkasan penting surat...",
                }
            ),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["kategori"].queryset = Kategori.objects.order_by("nama")

    def clean_tingkat_akses(self):
        nilai = self.cleaned_data.get("tingkat_akses")
        if nilai == TingkatAkses.SANGAT_RAHASIA and (
            self.user is None or self.user.role != Role.ADMIN
        ):
            raise forms.ValidationError("Petugas tidak dapat mengarsipkan surat Sangat Rahasia.")
        return nilai

    def clean_nomor_surat(self):
        nilai = (self.cleaned_data.get("nomor_surat") or "").strip()
        if not nilai:
            raise forms.ValidationError("Nomor surat wajib diisi.")
        return nilai


class KategoriForm(forms.ModelForm):
    class Meta:
        model = Kategori
        fields = ["nama", "deskripsi"]
        labels = {"nama": "Nama Kategori", "deskripsi": "Deskripsi"}
        widgets = {
            "nama": forms.TextInput(
                attrs={
                    "class": "input",
                    "placeholder": "Contoh: Kemahasiswaan",
                    "autofocus": True,
                }
            ),
            "deskripsi": forms.Textarea(
                attrs={
                    "class": "textarea",
                    "rows": 3,
                    "placeholder": "Surat terkait kegiatan BEM, UKM, KIP Kuliah, dan lomba mahasiswa.",
                }
            ),
        }

