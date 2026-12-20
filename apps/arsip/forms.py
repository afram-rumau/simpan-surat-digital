"""Formulir domain arsip."""
from django import forms

from apps.arsip.akses import tingkat_terlihat
from apps.arsip.konstanta import label_akses
from apps.arsip.models import Kategori, SumberPenerimaan, Surat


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
