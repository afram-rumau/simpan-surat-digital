/* Komponen Alpine unggah bertahap (chunked) untuk formulir surat. */
document.addEventListener('alpine:init', () => {
  if (!window.Alpine) return;

  window.Alpine.data('unggahanApp', (config) => ({
    config: config || {},
    files: [],
    urutan: 0,
    galatTotal: '',

    get terima() {
      return (item) => ['menunggu', 'memindai', 'bersih'].includes(item.status);
    },
    get totalDiterima() {
      return this.files
        .filter((f) => this.terima(f))
        .reduce((total, f) => total + (Number(f.ukuran) || 0), 0);
    },
    get persenTotal() {
      const maks = Number(this.config.maksTotal) || 1;
      return Math.min(100, (this.totalDiterima / maks) * 100).toFixed(1);
    },
    get ringkasanTotal() {
      return `${this.formatUkuran(this.totalDiterima)} / ${this.formatUkuran(this.config.maksTotal)}`;
    },
    get sedangMengunggah() {
      return this.files.some((f) => f.status === 'mengunggah');
    },

    formatUkuran(nilai) {
      let n = Number(nilai) || 0;
      const satuan = ['B', 'KB', 'MB', 'GB', 'TB'];
      let i = 0;
      while (n >= 1024 && i < satuan.length - 1) {
        n /= 1024;
        i += 1;
      }
      if (i === 0) return `${Math.round(n)} B`;
      return `${n.toFixed(1).replace('.', ',')} ${satuan[i]}`;
    },
    labelStatus(item) {
      if (item.status === 'mengunggah') return `Mengunggah ${item.persen}%`;
      if (item.status === 'menunggu') return 'Karantina';
      if (item.status === 'memindai') return 'Memindai...';
      if (item.status === 'bersih') return 'Bersih';
      if (item.status === 'ditolak') return `Ditolak: ${item.alasan || 'Gagal'}`;
      return item.status;
    },
    badgeKelas(item) {
      if (item.status === 'bersih') return 'bg-success text-on-success';
      if (item.status === 'ditolak') return 'bg-error text-on-error';
      return 'bg-warning text-on-warning';
    },

    pilihBerkas(event) {
      this.tambahBerkas(event.target.files);
      event.target.value = '';
    },
    jatuhkan(event) {
      this.tambahBerkas(event.dataTransfer ? event.dataTransfer.files : []);
    },
    tambahBerkas(daftar) {
      this.galatTotal = '';
      const maks = Number(this.config.maksTotal) || 0;
      const ekstensi = new Set((this.config.ekstensi || []).map((e) => String(e).toLowerCase()));
      for (const file of Array.from(daftar || [])) {
        const ext = file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : '';
        if (!ekstensi.has(ext)) {
          this.galatTotal = `Format berkas tidak diizinkan: ${file.name}`;
          continue;
        }
        if (file.size <= 0) {
          this.galatTotal = `Ukuran berkas tidak valid: ${file.name}`;
          continue;
        }
        if (this.totalDiterima + file.size > maks) {
          this.galatTotal = 'Total lampiran melebihi batas 1 GB per surat.';
          continue;
        }
        const item = {
          kunci: ++this.urutan,
          id: null,
          nama: file.name,
          ukuran: file.size,
          status: 'mengunggah',
          alasan: '',
          progres: 0,
          persen: 0,
          berkas: file,
          timer: null,
        };
        this.files.push(item);
        this.unggah(item);
      }
    },

    async kirimJson(url, body) {
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': this.config.csrf },
        body: JSON.stringify(body),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (e) {
        /* respons bukan JSON */
      }
      if (!res.ok) throw new Error(data.error || `Permintaan gagal (${res.status})`);
      return data;
    },

    async unggah(item) {
      try {
        const mulai = await this.kirimJson(this.config.mulaiUrl, {
          nama: item.nama,
          ukuran: item.ukuran,
        });
        item.id = mulai.id;
        const potonganMaks = Number(this.config.chunkMax) || 4 * 1024 * 1024;
        let offset = 0;
        while (offset < item.ukuran) {
          const potongan = item.berkas.slice(offset, offset + potonganMaks);
          const res = await fetch(
            `${this.config.potonganUrl.replace('__ID__', item.id)}?offset=${offset}`,
            {
              method: 'POST',
              headers: {
                'X-CSRFToken': this.config.csrf,
                'Content-Type': 'application/octet-stream',
              },
              body: potongan,
            }
          );
          let data = {};
          try {
            data = await res.json();
          } catch (e) {
            /* abaikan */
          }
          if (!res.ok) throw new Error(data.error || `Gagal mengunggah potongan (${res.status})`);
          offset = data.diterima;
          item.progres = offset;
          item.persen = Math.min(100, Math.round((offset / item.ukuran) * 100));
        }
        const selesai = await this.kirimJson(
          this.config.selesaiUrl.replace('__ID__', item.id),
          {}
        );
        item.status = selesai.status || 'menunggu';
        item.alasan = selesai.alasan || '';
        if (item.status === 'menunggu' || item.status === 'memindai') this.poll(item, 0);
      } catch (err) {
        item.status = 'ditolak';
        item.alasan = (err && err.message) || 'Gagal mengunggah';
      }
    },

    poll(item, ke) {
      if (item.status !== 'menunggu' && item.status !== 'memindai') return;
      if (ke >= 30) return; // tetap "Karantina" sampai halaman dimuat ulang
      item.timer = setTimeout(async () => {
        try {
          const res = await fetch(this.config.statusUrl.replace('__ID__', item.id), {
            headers: { 'X-CSRFToken': this.config.csrf },
          });
          if (!res.ok) throw new Error('status');
          const data = await res.json();
          item.status = data.status;
          item.alasan = data.alasan || '';
          if (item.status === 'menunggu' || item.status === 'memindai') this.poll(item, ke + 1);
        } catch (e) {
          this.poll(item, ke + 1);
        }
      }, 2000);
    },

    async batal(item) {
      if (item.timer) clearTimeout(item.timer);
      if (item.id) {
        try {
          await fetch(this.config.batalUrl.replace('__ID__', item.id), {
            method: 'POST',
            headers: { 'X-CSRFToken': this.config.csrf },
          });
        } catch (e) {
          /* abaikan */
        }
      }
      this.files = this.files.filter((f) => f.kunci !== item.kunci);
    },
  }));
});
