"""JSON endpoints the React app uses to sign people in and out.

They use the same Django users, sessions and CSRF protection as the existing
login page, so nothing about how accounts work changes.
"""
import json

from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import User
from apps.accounts.policy import google_enabled, google_required_for

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 15 * 60


def _user_json(user):
    return {
        "id": user.id,
        "username": user.username,
        "fullName": user.get_full_name() or user.username,
        "email": user.email,
        "role": user.role,
        "roleLabel": user.get_role_display(),
        "isSuperuser": user.is_superuser,
        "mustChangePassword": user.must_change_password,
    }


@never_cache
@ensure_csrf_cookie
@require_GET
def me_api(request):
    """Who is signed in? Also hands the browser its CSRF cookie."""
    user = request.user
    
    return JsonResponse({
       "user": _user_json(user) if user.is_authenticated else None,
       "googleEnabled": google_enabled(),
   })


@require_POST
def login_api(request):
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"error": "The login details could not be read."}, status=400)

    login_input = str(data.get("login", "")).strip()
    password = str(data.get("password", ""))
    if not login_input or not password:
        return JsonResponse({"error": "Enter your username or email, and your password."}, status=400)

    # Stop password guessing: 5 wrong attempts lock that name for 15 minutes.
    fail_key = f"login-fails:{login_input.lower()}"
    if cache.get(fail_key, 0) >= MAX_FAILED_ATTEMPTS:
        return JsonResponse({"error": "Too many wrong attempts. Try again in 15 minutes."}, status=429)

    # Same rule as the current login page: username first, then email.
    user = authenticate(request, username=login_input, password=password)
    account = None
    if account and account.is_active and account.check_password(password) and google_required_for(account):
           return JsonResponse(
               {"error": "Staff sign in with Google. Press the Sign in with Google button instead.",
                "code": "use_google"},
               status=403,
           )
    
    if user is None:
        account = User.objects.filter(email__iexact=login_input).first()
        if account:
            user = authenticate(request, username=account.username, password=password)

    if user is None:
        account = account or User.objects.filter(username__iexact=login_input).first()
        if account and not account.is_active and account.check_password(password):
            return JsonResponse({"error": "Your account is inactive. Contact the school office."}, status=403)
        cache.set(fail_key, cache.get(fail_key, 0) + 1, LOCKOUT_SECONDS)
        return JsonResponse({"error": "Invalid username/email or password."}, status=401)

    cache.delete(fail_key)
    login(request, user)
    return JsonResponse({"user": _user_json(user)})


@require_POST
def logout_api(request):
    logout(request)
    return JsonResponse({"ok": True})
