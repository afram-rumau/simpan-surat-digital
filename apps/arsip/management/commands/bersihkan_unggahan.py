"""Hapus unggahan sementara (staging) yang kedaluwarsa."""
from django.core.management.base import BaseCommand

from apps.arsip.services.unggahan import bersihkan_kedaluwarsa


class Command(BaseCommand):
    help = "Menghapus unggahan sementara yang kedaluwarsa beserta berkasnya."

    def handle(self, *args, **options):
        jumlah = bersihkan_kedaluwarsa()
        self.stdout.write(f"Dibersihkan: {jumlah} unggahan sementara.")
