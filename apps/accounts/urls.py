from django.urls import path

from apps.accounts import views

app_name = "accounts"

urlpatterns = [
    path("masuk/", views.masuk, name="masuk"),
    path("keluar/", views.keluar, name="keluar"),
    path("auth/google/", views.google_mulai, name="google_mulai"),
    path("auth/google/callback/", views.google_callback, name="google_callback"),
    path("pengguna/", views.pengguna_daftar, name="pengguna_daftar"),
    path("pengguna/tambah/", views.pengguna_tambah, name="pengguna_tambah"),
    path("pengguna/<int:pk>/ubah/", views.pengguna_ubah, name="pengguna_ubah"),
    path("pengguna/<int:pk>/reset/", views.pengguna_reset, name="pengguna_reset"),
    path("pengguna/<int:pk>/toggle/", views.pengguna_toggle, name="pengguna_toggle"),
]
