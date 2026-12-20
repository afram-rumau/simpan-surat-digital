"""Buat atau perbarui akun Administrator pertama."""
import os

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User


class Command(BaseCommand):
    help = "Membuat/memperbarui akun Administrator dari env ADMIN_USERNAME, ADMIN_EMAIL, ADMIN_PASSWORD."

    def add_arguments(self, parser):
        parser.add_argument("--username", default=os.environ.get("ADMIN_USERNAME", ""))
        parser.add_argument("--email", default=os.environ.get("ADMIN_EMAIL", ""))
        parser.add_argument("--password", default=os.environ.get("ADMIN_PASSWORD", ""))
        parser.add_argument("--nama", default=os.environ.get("ADMIN_NAMA", "Administrator"))

    def handle(self, *args, **options):
        username = (options["username"] or "").strip()
        email = (options["email"] or "").strip()
        password = options["password"] or ""
        nama = (options["nama"] or "").strip() or "Administrator"

        if not username or not email or not password:
            raise CommandError(
                "Isi --username, --email, --password (atau env ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD)."
            )
        if len(password) < 8:
            raise CommandError("Kata sandi minimal 8 karakter.")

        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            user = User(username=username)
        user.username = username
        user.email = email
        user.nama_lengkap = nama
        user.role = Role.ADMIN
        user.is_active = True
        user.is_staff = True
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Administrator '{username}' siap digunakan."))
