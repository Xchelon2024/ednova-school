from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.decorators import (  # Assuming decorator helper from previous setup
    role_required,
)
from apps.accounts.models import User

from .forms import (
    AcademicClassForm,
    AcademicSessionForm,
    AcademicTermForm,
    BulkClassSubjectForm,
    ClassArmForm,
    ClassSubjectForm,
    SubjectForm,
)
from .models import (
    AcademicClass,
    AcademicSession,
    AcademicTerm,
    ClassArm,
    ClassSubject,
    Subject,
)

# -----------------------------------------------------------------------------
# ACADEMIC SESSIONS
# -----------------------------------------------------------------------------


@login_required
def session_list(request):
    sessions = AcademicSession.objects.all()
    return render(
        request,
        "academics/session_list.html",
        {"sessions": sessions},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def session_create(request):
    form = AcademicSessionForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic Session created successfully.")
        return redirect("academics:session_list")

    return render(
        request,
        "academics/session_form.html",
        {"form": form},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def session_update(request, pk):
    session = get_object_or_404(AcademicSession, pk=pk)
    form = AcademicSessionForm(request.POST or None, instance=session)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic Session updated successfully.")
        return redirect("academics:session_list")

    return render(
        request,
        "academics/session_form.html",
        {"form": form},
    )


# -----------------------------------------------------------------------------
# ACADEMIC TERMS
# -----------------------------------------------------------------------------


@login_required
def term_list(request):
    terms = AcademicTerm.objects.select_related("academic_session").all()
    return render(
        request,
        "academics/term_list.html",
        {"terms": terms},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def term_create(request):
    form = AcademicTermForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic Term created successfully.")
        return redirect("academics:term_list")

    return render(
        request,
        "academics/term_form.html",
        {"form": form},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def term_update(request, pk):
    obj = get_object_or_404(AcademicTerm, pk=pk)
    form = AcademicTermForm(request.POST or None, instance=obj)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic Term updated successfully.")
        return redirect("academics:term_list")

    return render(
        request,
        "academics/term_form.html",
        {"form": form},
    )


# -----------------------------------------------------------------------------
# ACADEMIC CLASSES
# -----------------------------------------------------------------------------


@login_required
def academic_class_list(request):
    academic_classes = AcademicClass.objects.all()
    return render(
        request,
        "academics/academic_class_list.html",
        {"academic_classes": academic_classes},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def academic_class_create(request):
    form = AcademicClassForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic Class created successfully.")
        return redirect("academics:academic_class_list")

    return render(
        request,
        "academics/academic_class_form.html",
        {"form": form},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def academic_class_update(request, pk):
    academic_class = get_object_or_404(AcademicClass, pk=pk)
    form = AcademicClassForm(request.POST or None, instance=academic_class)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic Class updated successfully.")
        return redirect("academics:academic_class_list")

    return render(
        request,
        "academics/academic_class_form.html",
        {"form": form},
    )


# -----------------------------------------------------------------------------
# CLASS ARMS
# -----------------------------------------------------------------------------


@login_required
def classarm_list(request):
    classarms = ClassArm.objects.select_related("academic_class").all()
    return render(
        request,
        "academics/classarm_list.html",
        {"classarms": classarms},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def classarm_create(request):
    form = ClassArmForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Class Arm created successfully.")
        return redirect("academics:classarm_list")

    return render(
        request,
        "academics/classarm_form.html",
        {"form": form},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def classarm_update(request, pk):
    classarm = get_object_or_404(ClassArm, pk=pk)
    form = ClassArmForm(request.POST or None, instance=classarm)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Class Arm updated successfully.")
        return redirect("academics:classarm_list")

    return render(
        request,
        "academics/classarm_form.html",
        {"form": form},
    )


# -----------------------------------------------------------------------------
# SUBJECTS
# -----------------------------------------------------------------------------


@login_required
def subject_list(request):
    subjects = Subject.objects.all()
    return render(
        request,
        "academics/subject_list.html",
        {"subjects": subjects},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def subject_create(request):
    form = SubjectForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Subject created successfully.")
        return redirect("academics:subject_list")

    return render(
        request,
        "academics/subject_form.html",
        {"form": form},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def subject_update(request, pk):
    # FIXED: Renamed local variable from 'session' to 'subject'
    subject = get_object_or_404(Subject, pk=pk)

    form = SubjectForm(request.POST or None, instance=subject)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Subject updated successfully.")
        return redirect("academics:subject_list")

    return render(
        request,
        "academics/subject_form.html",
        {"form": form},
    )


# -----------------------------------------------------------------------------
# CLASS SUBJECTS
# -----------------------------------------------------------------------------


@login_required
def class_subject_list(request):
    queryset = ClassSubject.objects.select_related(
        "academic_class", "subject"
    ).order_by("academic_class__name", "subject__name")

    # 1. Search Query Filter
    search_query = request.GET.get("search", "").strip()
    if search_query:
        queryset = queryset.filter(
            Q(academic_class__name__icontains=search_query)
            | Q(subject__name__icontains=search_query)
            | Q(subject__code__icontains=search_query)
        )

    # 2. Academic Class Filter
    academic_class_id = request.GET.get("academic_class", "").strip()
    if academic_class_id:
        queryset = queryset.filter(academic_class_id=academic_class_id)

    # 3. Compulsory / Elective Filter
    is_compulsory = request.GET.get("is_compulsory", "").strip()
    if is_compulsory in ["true", "false"]:
        queryset = queryset.filter(is_compulsory=(is_compulsory == "true"))

    # 4. Active Status Filter
    active = request.GET.get("active", "").strip()
    if active in ["true", "false"]:
        queryset = queryset.filter(active=(active == "true"))

    # 5. Pagination Setup
    paginator = Paginator(queryset, 20)
    page_number = request.GET.get("page", 1)

    try:
        class_subjects = paginator.page(page_number)
    except PageNotAnInteger:
        class_subjects = paginator.page(1)
    except EmptyPage:
        class_subjects = paginator.page(paginator.num_pages)

    classes = AcademicClass.objects.all()

    return render(
        request,
        "academics/class_subject_list.html",
        {
            "class_subjects": class_subjects,
            "classes": classes,
        },
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_subject_create(request):
    form = BulkClassSubjectForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        academic_class = form.cleaned_data["academic_class"]
        selected_subjects = form.cleaned_data["subjects"]
        is_compulsory = form.cleaned_data["is_compulsory"]
        active = form.cleaned_data["active"]

        existing_subject_ids = set(
            ClassSubject.objects.filter(
                academic_class=academic_class
            ).values_list("subject_id", flat=True)
        )

        new_assignments = []
        skipped_count = 0

        for subject in selected_subjects:
            if subject.id in existing_subject_ids:
                skipped_count += 1
            else:
                new_assignments.append(
                    ClassSubject(
                        academic_class=academic_class,
                        subject=subject,
                        is_compulsory=is_compulsory,
                        active=active,
                    )
                )

        if new_assignments:
            ClassSubject.objects.bulk_create(new_assignments)
            messages.success(
                request,
                f"Successfully assigned {len(new_assignments)} subject(s) to {academic_class.name}.",
            )

        if skipped_count > 0:
            messages.warning(
                request,
                f"{skipped_count} subject(s) were skipped because they were already assigned to {academic_class.name}.",
            )

        return redirect("academics:class_subject_list")

    return render(
        request,
        "academics/class_subject_form.html",
        {
            "form": form,
            "subjects": Subject.objects.all(),
        },
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_subject_update(request, pk):
    obj = get_object_or_404(ClassSubject, pk=pk)
    form = ClassSubjectForm(request.POST or None, instance=obj)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request, "Class subject assignment updated successfully."
        )
        return redirect("academics:class_subject_list")

    return render(
        request,
        "academics/class_subject_form.html",
        {"form": form},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_subject_toggle_status(request, pk):
    obj = get_object_or_404(ClassSubject, pk=pk)
    obj.active = not obj.active
    obj.save()
    messages.success(
        request,
        f"Updated status for {obj.subject.name} in {obj.academic_class.name}.",
    )
    return redirect("academics:class_subject_list")


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_subject_delete(request, pk):
    obj = get_object_or_404(ClassSubject, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(
            request, "Class subject assignment removed successfully."
        )
    return redirect("academics:class_subject_list")