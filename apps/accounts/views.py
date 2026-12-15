from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render, get_object_or_404
from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import AcademicSession
from django.views.decorators.http import require_POST
from apps.accounts.forms import AdminUserUpdateForm
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash



def get_dashboard_url(user):

    if user.role in [
        User.Role.SUPER_ADMIN,
        User.Role.ADMIN,
    ]:
        return "dashboard"

    if user.role == User.Role.TEACHER:
        return "staff:teacher_dashboard"

    if user.role == User.Role.STUDENT:
        return "students:dashboard"

    if user.role == User.Role.ACCOUNTANT:
        return "finance:dashboard"

    return "dashboard"


def login_view(request):
    if request.user.is_authenticated:
        return redirect(get_dashboard_url(request.user))

    if request.method == "POST":
        login_input = request.POST.get("login", "").strip()
        password = request.POST.get("password", "")

        # 1. Try authenticating via username
        user = authenticate(
            request,
            username=login_input,
            password=password,
        )

        # 2. If username authentication failed, try email lookup
        if user is None:
            try:
                account = User.objects.get(email__iexact=login_input)
                user = authenticate(
                    request,
                    username=account.username,
                    password=password,
                )
            except User.DoesNotExist:
                user = None

        # 3. Process result
        if user is not None:
            if not user.is_active:
                messages.error(request, "Your account is inactive.")
                return redirect("accounts:login")

            login(request, user)
            return redirect(get_dashboard_url(user))

        messages.error(request, "Invalid username/email or password.")

    # GET request or failed POST rendering
    return render(request, "accounts/login.html")


def logout_view(request):

    logout(request)

    return redirect(
        "accounts:login"
    )





@login_required
# Strict Admin-only action
@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def edit_user_view(request, user_id):
    # Ensure only Admin or Super Admin can edit users
    if request.user.role not in [User.Role.SUPER_ADMIN, User.Role.ADMIN]:
        messages.error(request, "Permission denied.")
        return redirect(get_dashboard_url(request.user))

    target_user = get_object_or_404(User, pk=user_id)

    if request.method == "POST":
        form = AdminUserUpdateForm(request.POST, instance=target_user)
        if form.is_valid():
            form.save()
            messages.success(request, f"User {target_user.get_full_name() or target_user.username} updated successfully.")
            return redirect("accounts:edit_user", user_id=target_user.id)
    else:
        form = AdminUserUpdateForm(instance=target_user)

    context = {
        "form": form,
        "target_user": target_user,
    }
    return render(request, "accounts/edit_user.html", context)


@login_required
@require_POST
# Strict Admin-only action
@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def reset_user_default_password_view(request, user_id):
    if request.user.role not in [User.Role.SUPER_ADMIN, User.Role.ADMIN]:
        messages.error(request, "Permission denied.")
        return redirect(get_dashboard_url(request.user))

    target_user = get_object_or_404(User, pk=user_id)

    # Determine default based on target user's role
    if target_user.role == User.Role.TEACHER:
        default_pw = "Teacher@123"
    elif target_user.role == User.Role.STUDENT:
        default_pw = "Student@123"
    else:
        default_pw = "User@123"

    target_user.set_password(default_pw)
    target_user.save()

    messages.success(
        request, 
        f"Password for {target_user.get_full_name() or target_user.username} has been reset to: {default_pw}"
    )
    return redirect(request.META.get("HTTP_REFERER", "dashboard"))








@login_required
def change_password_view(request):
    if request.method == "POST":
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            user.must_change_password = False
            user.save(update_fields=["must_change_password"])
            # Keeps the user's session active after password change
            update_session_auth_hash(request, user)
            messages.success(request, "Your password was changed successfully!")
            return redirect(get_dashboard_url(request.user))
        else:
            messages.error(request, "Please correct the error below.")
    else:
        form = PasswordChangeForm(user=request.user)

    return render(request, "accounts/change_password.html", {"form": form})