"""Worker pemindaian antivirus: proses antrean Lampiran & UnggahanSementara berstatus menunggu."""
import logging
import signal
import time

from django.core.management.base import BaseCommand

from apps.arsip.services.scan import proses_antrean_scan

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Memproses antrean pemindaian antivirus untuk lampiran/unggahan berstatus menunggu."

    def add_arguments(self, parser):
        parser.add_argument("--sekali", action="store_true", help="Proses satu putaran lalu keluar.")
        parser.add_argument("--interval", type=float, default=2.0, help="Jeda antarpolling (detik).")

    def handle(self, *args, **options):
        if options["sekali"]:
            jumlah = proses_antrean_scan()
            self.stdout.write(f"Diproses: {jumlah} objek.")
            return

        berhenti = {"ya": False}

        def _tanda_stop(signum, frame):
            berhenti["ya"] = True

        for nama_sinyal in ("SIGTERM", "SIGINT"):
            sinyal = getattr(signal, nama_sinyal, None)
            if sinyal is not None:
                try:
                    signal.signal(sinyal, _tanda_stop)
                except (ValueError, OSError):
                    pass

        self.stdout.write("scan_worker berjalan. Tekan Ctrl+C untuk berhenti.")
        jeda = max(0.5, float(options["interval"]))
        while not berhenti["ya"]:
            try:
                proses_antrean_scan()
            except Exception:
                logger.exception("Galat pada putaran scan_worker")
            time.sleep(jeda)
        self.stdout.write("scan_worker berhenti.")
