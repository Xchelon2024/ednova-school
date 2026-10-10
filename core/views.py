from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import get_object_or_404, redirect, render

from .forms import SchoolForm
from apps.accounts.models import User
from .models import School
from apps.accounts.decorators import role_required

staff_required = user_passes_test(lambda u: u.is_staff or u.is_superuser)


@login_required
# Strict Admin-only action
@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def school_list(request):
    return render(request, "core/school_list.html", {
        "schools": School.objects.all().order_by("name"),
    })


@login_required
# Strict Admin-only action
@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def school_create(request):
    form = SchoolForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "School created successfully.")
        return redirect("core:school_list")
    return render(request, "core/school_form.html", {
        "form": form,
        "title": "Add School",
    })


@login_required
@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def school_update(request, pk):
    school = get_object_or_404(School, pk=pk)
    form = SchoolForm(request.POST or None, request.FILES or None, instance=school)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "School updated successfully.")
        return redirect("core:school_list")
    return render(request, "core/school_form.html", {
        "form": form,
        "title": "Edit School",
    })


@login_required
@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def school_delete(request, pk):
    school = get_object_or_404(School, pk=pk)
    if request.method == "POST":
        school.delete()
        messages.success(request, "School deleted.")
        return redirect("core:school_list")
    return render(request, "core/school_confirm_delete.html", {"school": school})