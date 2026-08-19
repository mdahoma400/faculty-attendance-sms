"""Reusable access-control decorators."""
from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def role_required(*roles):
    """Restrict a view to users holding one of ``roles`` (superusers always pass).

    Usage::

        @role_required("ADMIN")
        def manage_devices(request): ...
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect("accounts:login")
            if user.is_superuser or user.role in roles:
                return view_func(request, *args, **kwargs)
            messages.error(request, "You do not have permission to access that page.")
            raise PermissionDenied("Insufficient role for this resource.")

        return _wrapped

    return decorator


def admin_required(view_func):
    """Shortcut decorator restricting a view to administrators."""
    return role_required("ADMIN")(view_func)
