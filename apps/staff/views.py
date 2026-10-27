from datetime import date
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import (
    AcademicClass,
    AcademicSession,
    AcademicTerm,
    ClassArm,
    ClassSubject,
)
from apps.attendance.models import AttendanceRecord
from apps.students.models import Student

from .forms import StaffAdmissionForm, StaffUpdateForm
from .models import ClassTeacher, Staff, TeacherSubject
from .services import StaffAdmissionService


# -----------------------------------------------------------------------------
# STAFF ADMINISTRATION (ADMIN ONLY)
# -----------------------------------------------------------------------------


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def admit_staff(request):
    if request.method == "POST":
        form = StaffAdmissionForm(request.POST, request.FILES)
        if form.is_valid():
            StaffAdmissionService.admit(**form.cleaned_data)
            messages.success(request, "Staff member admitted successfully.")
            return redirect("staff:list")
    else:
        form = StaffAdmissionForm()

    return render(request, "staff/admission.html", {"form": form})


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def staff_list(request):
    queryset = Staff.objects.select_related("user", "department").order_by(
        "staff_id"
    )

    search = request.GET.get("q")
    if search:
        queryset = (
            queryset.filter(user__first_name__icontains=search)
            | queryset.filter(user__last_name__icontains=search)
            | queryset.filter(staff_id__icontains=search)
        )

    paginator = Paginator(queryset, 15)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "staff/list.html",
        {"page_obj": page_obj, "search": search},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def staff_detail(request, pk):
    staff = get_object_or_404(Staff, pk=pk)
    return render(request, "staff/detail.html", {"staff": staff})


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def staff_update(request, pk):
    staff = get_object_or_404(Staff.objects.select_related("user"), pk=pk)
    was_active = staff.active

    if request.method == "POST":
        form = StaffUpdateForm(request.POST, request.FILES, instance=staff)

        if form.is_valid():
            updated_staff = form.save()

            user = staff.user
            user.first_name = form.cleaned_data["first_name"]
            user.last_name = form.cleaned_data["last_name"]
            user.email = form.cleaned_data["email"]
            user.save()

            if was_active and not updated_staff.active:
                TeacherSubject.objects.filter(
                    teacher=updated_staff, active=True
                ).update(active=False)

                messages.success(
                    request,
                    "Teacher deactivated successfully. Their teaching assignments have also been deactivated.",
                )
            elif not was_active and updated_staff.active:
                messages.success(
                    request,
                    "Teacher activated successfully. Previous teaching assignments remain inactive.",
                )
            else:
                messages.success(
                    request, "Teacher details updated successfully."
                )

            return redirect("staff:detail", pk=staff.pk)

    else:
        form = StaffUpdateForm(instance=staff)
        form.fields["first_name"].initial = staff.user.first_name
        form.fields["last_name"].initial = staff.user.last_name
        form.fields["email"].initial = staff.user.email

    return render(request, "staff/update.html", {"form": form, "staff": staff})






@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def assign_subjects(request, pk):
    teacher = get_object_or_404(Staff, pk=pk)

    if request.method == "POST":
        academic_class = get_object_or_404(
            AcademicClass, pk=request.POST.get("academic_class")
        )
        class_arm = get_object_or_404(
            ClassArm, pk=request.POST.get("class_arm")
        )
        subject_ids = request.POST.getlist("subjects")

        with transaction.atomic():
            # 1. If this teacher is already assigned to ANY other class, deactivate or remove that old assignment first
            ClassTeacher.objects.filter(teacher=teacher).update(active=False)

            # 2. Deactivate any existing active teacher for this target class arm
            ClassTeacher.objects.filter(class_arm=class_arm, active=True).update(active=False)

            # 3. Now safely create or update the assignment using the teacher as the unique identifier
            ClassTeacher.objects.update_or_create(
                teacher=teacher,
                defaults={"class_arm": class_arm, "active": True},
            )
       
            # Remove this teacher's previous assignments for this arm
            TeacherSubject.objects.filter(
                teacher=teacher, class_arm=class_arm
            ).delete()

            # Assign selected subjects to this teacher
            new_assignments = [
                TeacherSubject(
                    teacher=teacher,
                    academic_class=academic_class,
                    class_arm=class_arm,
                    subject_id=sub_id,
                )
                for sub_id in subject_ids
            ]
            TeacherSubject.objects.bulk_create(new_assignments)

        messages.success(
            request, f"Subject assignments updated for {teacher.full_name}."
        )
        return redirect("staff:detail", pk=teacher.pk)

    context = {
        "teacher": teacher,
        "classes": AcademicClass.objects.all(),
        "arms": ClassArm.objects.all(),
        "subjects": ClassSubject.objects.select_related(
            "subject", "academic_class"
        ),
        "assignments": TeacherSubject.objects.filter(
            teacher=teacher
        ).select_related("academic_class", "class_arm", "subject"),
    }

    return render(request, "staff/assign_subjects.html", context)







@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def assign_class_teacher(request):
    if request.method == "POST":
        teacher_id = request.POST.get("teacher")
        class_arm_id = request.POST.get("class_arm")

        teacher = get_object_or_404(Staff, pk=teacher_id, active=True)
        class_arm = get_object_or_404(ClassArm, pk=class_arm_id)

        with transaction.atomic():
            # 1. Optional: If you want a class arm to only have one active teacher,
            # deactivate any other teacher currently assigned to this class arm.
            ClassTeacher.objects.filter(
                class_arm=class_arm, active=True
            ).exclude(teacher=teacher).update(active=False)

            # 2. CORRECT: Look up by 'teacher' so Django updates their existing 
            # record in-place instead of attempting to insert a duplicate teacher_id row.
            ClassTeacher.objects.update_or_create(
                teacher=teacher,  # <--- THIS MUST BE THE LOOKUP KEY
                defaults={"class_arm": class_arm, "active": True},  # <--- CLASS_ARM GOES HERE
            )

        messages.success(
            request,
            f"{teacher.full_name} assigned as class teacher for {class_arm}.",
        )
        return redirect("staff:class_teacher_list")

    assignments = ClassTeacher.objects.select_related(
        "teacher__user", "class_arm__academic_class"
    ).order_by("class_arm__academic_class__name", "class_arm__name")

    teachers = (
        Staff.objects.filter(active=True)
        .select_related("user")
        .order_by("user__first_name", "user__last_name")
    )

    class_arms = ClassArm.objects.select_related("academic_class").order_by(
        "academic_class__name", "name"
    )

    return render(
        request,
        "staff/class_teachers.html",
        {
            "assignments": assignments,
            "teachers": teachers,
            "class_arms": class_arms,
        },
    )









# -----------------------------------------------------------------------------
# TEACHER DASHBOARDS & CLASS MANAGEMENT (TEACHERS / ADMINS)
# -----------------------------------------------------------------------------


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def teacher_dashboard(request):
    teacher = get_object_or_404(
        Staff.objects.select_related("user", "department"),
        user=request.user,
        active=True,
    )

    assignments = TeacherSubject.objects.filter(
        teacher=teacher, active=True
    ).select_related("academic_class", "class_arm", "subject")

    class_teacher_assignment = (
        ClassTeacher.objects.filter(teacher=teacher, active=True)
        .select_related("class_arm__academic_class")
        .first()
    )

    class_teacher_students = Student.objects.none()
    if class_teacher_assignment:
        class_teacher_students = (
            Student.objects.filter(
                class_arm=class_teacher_assignment.class_arm, active=True
            )
            .select_related("user", "class_arm", "academic_class")
            .order_by("user__last_name", "user__first_name")
        )

    context = {
        "teacher": teacher,
        "assignments": assignments,
        "subject_count": assignments.values("subject").distinct().count(),
        "class_count": assignments.values("class_arm").distinct().count(),
        "assignment_count": assignments.count(),
        "class_teacher_assignment": class_teacher_assignment,
        "class_teacher_students": class_teacher_students,
        "class_teacher_student_count": class_teacher_students.count(),
    }

    return render(request, "staff/teacher_dashboard.html", context)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_teacher_dashboard(request):
    teacher = get_object_or_404(
        Staff.objects.select_related("user"),
        user=request.user,
        active=True,
    )

    assignment = get_object_or_404(
        ClassTeacher.objects.select_related("class_arm__academic_class"),
        teacher=teacher,
        active=True,
    )

    students = (
        Student.objects.filter(class_arm=assignment.class_arm, active=True)
        .select_related("user", "class_arm", "academic_class")
        .order_by("user__last_name", "user__first_name")
    )

    context = {
        "teacher": teacher,
        "assignment": assignment,
        "class_arm": assignment.class_arm,
        "students": students,
        "student_count": students.count(),
    }

    return render(request, "staff/class_teacher_dashboard.html", context)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_teacher_students(request):
    teacher = get_object_or_404(Staff, user=request.user, active=True)

    assignment = get_object_or_404(
        ClassTeacher.objects.select_related("class_arm__academic_class"),
        teacher=teacher,
        active=True,
    )

    students = (
        Student.objects.filter(class_arm=assignment.class_arm, active=True)
        .select_related("user", "class_arm", "academic_class")
        .order_by("user__last_name", "user__first_name")
    )

    boys_count = students.filter(gender__iexact="Male").count()
    girls_count = students.filter(gender__iexact="Female").count()

    today = timezone.localdate()
    current_session = AcademicSession.objects.filter(is_current=True).first()
    current_term = (
        AcademicTerm.objects.filter(
            academic_session=current_session, is_current=True
        ).first()
        if current_session
        else None
    )

    today_attendance_percentage = 0
    if current_term and current_session:
        today_records = AttendanceRecord.objects.filter(
            student__class_arm=assignment.class_arm,
            academic_session=current_session,
            academic_term=current_term,
            date=today,
        )
        today_total = today_records.count()
        today_present = today_records.filter(
            status__in=["present", "late"]
        ).count()

        if today_total > 0:
            today_attendance_percentage = (today_present / today_total) * 100

    context = {
        "teacher": teacher,
        "assignment": assignment,
        "class_arm": assignment.class_arm,
        "students": students,
        "student_count": students.count(),
        "boys_count": boys_count,
        "girls_count": girls_count,
        "today_attendance_percentage": today_attendance_percentage,
    }

    return render(request, "staff/class_teacher_students.html", context)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def take_class_attendance(request):
    teacher = get_object_or_404(Staff, user=request.user, active=True)

    assignment = get_object_or_404(
        ClassTeacher.objects.select_related("class_arm__academic_class"),
        teacher=teacher,
        active=True,
    )

    students = (
        Student.objects.filter(class_arm=assignment.class_arm, active=True)
        .select_related("user")
        .order_by("user__last_name", "user__first_name")
    )

    current_session = AcademicSession.objects.filter(is_current=True).first()
    current_term = (
        AcademicTerm.objects.filter(
            academic_session=current_session, is_current=True
        ).first()
        if current_session
        else None
    )

    if not current_session or not current_term:
        messages.error(
            request, "No active academic session and term have been set."
        )
        return redirect("staff:teacher_dashboard")

    today = timezone.localdate()
    selected_date_param = request.GET.get("date")

    if selected_date_param:
        try:
            selected_date = date.fromisoformat(selected_date_param)
        except ValueError:
            selected_date = today
    else:
        selected_date = today

    if request.method == "POST":
        selected_date_raw = request.POST.get("attendance_date")
        if selected_date_raw:
            try:
                selected_date = date.fromisoformat(selected_date_raw)
            except: ValueError
