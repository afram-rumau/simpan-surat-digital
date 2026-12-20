from django.urls import path

from apps.accounts import views

app_name = "accounts"

urlpatterns = [
    path("masuk/", views.masuk, name="masuk"),
    path("keluar/", views.keluar, name="keluar"),
    path("auth/google/", views.google_mulai, name="google_mulai"),
    path("auth/google/callback/", views.google_callback, name="google_callback"),
]
