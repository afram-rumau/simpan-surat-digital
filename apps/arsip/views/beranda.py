from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from apps.accounts.permissions import url_beranda


@login_required
def beranda(request):
    return redirect(url_beranda(request.user))
