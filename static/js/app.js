/* Interaksi ringan Simpan Surat Digital (Alpine.js + Lucide). */
document.addEventListener('alpine:init', () => {
  window.Alpine.data('konfirmasiModal', () => ({
    buka: false,
    judul: '',
    pesan: '',
    formId: '',
    labelTombol: 'Ya, lanjutkan',
    tampilkan(judul, pesan, formId, labelTombol) {
      this.judul = judul;
      this.pesan = pesan;
      this.formId = formId;
      this.labelTombol = labelTombol || 'Ya, lanjutkan';
      this.buka = true;
    },
    konfirmasi() {
      const form = this.formId ? document.getElementById(this.formId) : null;
      this.buka = false;
      if (form) form.submit();
    },
  }));
});

function segarkanIkon() {
  if (window.lucide && typeof window.lucide.createIcons === 'function') {
    window.lucide.createIcons();
  }
}
document.addEventListener('DOMContentLoaded', segarkanIkon);
document.addEventListener('htmx:afterSwap', segarkanIkon);
document.addEventListener('htmx:afterSettle', segarkanIkon);
