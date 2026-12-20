"""Formulir autentikasi."""
from django import forms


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
