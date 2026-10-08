# apps/accounts/decorators.py
from functools import wraps
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def role_required(allowed_roles=None):
    """Decorator to ensure user is logged in AND has one of the allowed roles.

    Usage: @role_required(['ADMIN', 'SUPER_ADMIN'])
    """
    if allowed_roles is None:
        allowed_roles = []

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # 1. Ensure user is authenticated
            if not request.user.is_authenticated:
                return redirect("login")

            # 2. Superusers bypass role checks
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            # 3. Check role authorization
            if request.user.role in allowed_roles:
                return view_func(request, *args, **kwargs)

            # Raise 403 Forbidden if user role is not permitted
            raise PermissionDenied

        return _wrapped_view

    return decorator
