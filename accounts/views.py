"""Authentication views: login / logout."""
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from audit.utils import record_audit
from .forms import StyledLoginForm


@never_cache
@csrf_protect
def login_view(request):
    """Render and process the secure login form."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = StyledLoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        record_audit(
            request, action=record_audit.LOGIN, instance=user,
            description=f"User '{user.username}' signed in.",
        )
        messages.success(request, f"Welcome back, {user.get_full_name() or user.username}.")
        return redirect(request.GET.get("next") or "dashboard:home")

    return render(request, "accounts/login.html", {"form": form})


@login_required
def logout_view(request):
    """Log the current user out."""
    username = request.user.username
    record_audit(
        request, action=record_audit.LOGOUT, instance=request.user,
        description=f"User '{username}' signed out.",
    )
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("accounts:login")
