from functools import wraps

from django.http import JsonResponse


def api_role_required(roles):
    """Guard for JSON endpoints. Same rule as role_required: superusers always pass.

    Unlike role_required it answers with JSON (401 / 403) instead of redirecting to a page,
    which is what the React app expects.
    """
    allowed = {str(r) for r in roles}

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return JsonResponse({"error": "Please log in."}, status=401)
            if not (user.is_superuser or user.role in allowed):
                return JsonResponse({"error": "You do not have permission to do this."}, status=403)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
