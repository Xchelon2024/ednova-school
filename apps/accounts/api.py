"""JSON endpoints the React app uses to sign people in and out.

They use the same Django users, sessions and CSRF protection as the existing
login page, so nothing about how accounts work changes.
"""
import json

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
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
        "canChangePassword": not google_required_for(user),
        # Google-only staff have no password to change, so don't nag them.
        "mustChangePassword": user.must_change_password and not google_required_for(user),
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


@require_POST
def change_password_api(request):
    """The signed-in person replaces their own password."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    if google_required_for(request.user):
        return JsonResponse({"error": "You sign in with Google, so there is no school password to change."}, status=400)
    try:
        data = json.loads(request.body or b"{}")
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        return JsonResponse({"error": "The details could not be read."}, status=400)

    form = PasswordChangeForm(user=request.user, data=data)
    valid = form.is_valid()
    if valid and data.get("new_password1") == data.get("old_password"):
        form.add_error("new_password1", "Choose a password that is different from your current one.")
        valid = False
    if not valid:
        errors = {field: [str(e) for e in errs] for field, errs in form.errors.items()}
        return JsonResponse({"error": "Your password was not changed. See the notes below.", "errors": errors}, status=400)

    user = form.save()
    user.must_change_password = False
    user.save(update_fields=["must_change_password"])
    update_session_auth_hash(request, user)  # stay signed in
    return JsonResponse({"ok": True})
