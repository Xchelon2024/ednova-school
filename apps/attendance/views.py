import json
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q, Value, FloatField
from django.db.models.functions import Cast, Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.academics.models import AcademicSession, AcademicTerm, ClassArm
from apps.staff.models import ClassTeacher, Staff
from apps.students.models import Student
from core.models import SchoolCalendar



from django.db.models import F

from django.db import transaction
from django.utils import timezone

from apps.academics.models import ClassArm, AcademicTerm

from apps.attendance.models import AttendanceRecord
# Ensure your helper function is imported correctly:
# from .utils import get_active_session 
from django.contrib import messages




def get_active_session():
    """Helper to retrieve the active/current AcademicSession regardless of field name."""
    if hasattr(AcademicSession, 'is_active'):
        return AcademicSession.objects.filter(is_active=True).first()
    return AcademicSession.objects.filter(is_current=True).first()


def get_active_term(academic_session):
    """Helper to retrieve the active/current AcademicTerm for a session."""
    if hasattr(AcademicTerm, 'is_active'):
        term = AcademicTerm.objects.filter(academic_session=academic_session, is_active=True).first()
    else:
        term = AcademicTerm.objects.filter(academic_session=academic_session, is_current=True).first()
    return term or AcademicTerm.objects.filter(academic_session=academic_session).order_by("start_date").first()







@login_required
def attendance_register(request, class_arm_id):
    user = request.user
    is_admin = user.is_superuser or (hasattr(user, 'role') and user.role in ['admin', 'superadmin'])

    class_arm = get_object_or_404(ClassArm, pk=class_arm_id)
    teacher = getattr(user, 'staff_profile', None)

    # Permission & Class Teacher Resolution
    if is_admin:
        class_teacher = ClassTeacher.objects.filter(
            class_arm=class_arm,
            active=True
        ).select_related("teacher", "class_arm").first()
    else:
        if not teacher or not teacher.active:
            messages.error(request, "You do not have active staff permissions.")
            return redirect("dashboard")

        class_teacher = get_object_or_404(
            ClassTeacher.objects.select_related("class_arm", "teacher"),
            teacher=teacher,
            class_arm=class_arm,
            active=True,
        )

    # Automatically fetch active Session and Term using your helpers
    academic_session = get_active_session()
    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set by the administrator.",
        )
        return redirect("dashboard")

    selected_term = get_active_term(academic_session)
    if not selected_term:
        messages.error(
            request,
            "No active academic term found for the current session.",
        )
        return redirect("dashboard")

    # Iso-formatted term boundaries for Datepicker min/max constraints
    term_start_str = selected_term.start_date.isoformat()
    term_end_str = selected_term.end_date.isoformat()

    # Parse selected date or default to today
    selected_date = request.GET.get("date")
    if selected_date:
        try:
            attendance_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
        except ValueError:
            attendance_date = timezone.localdate()
    else:
        attendance_date = timezone.localdate()

    # Clamp attendance date inside active term boundaries if out of range
    if attendance_date < selected_term.start_date:
        attendance_date = selected_term.start_date
    elif attendance_date > selected_term.end_date:
        attendance_date = selected_term.end_date

    # Validation Checks
    is_within_term = selected_term.start_date <= attendance_date <= selected_term.end_date
    is_weekend = attendance_date.weekday() >= 5

    calendar_event = SchoolCalendar.objects.filter(
        academic_session=academic_session,
        date=attendance_date,
    ).first()

    school_calendar_events = SchoolCalendar.objects.filter(
        academic_session=academic_session,
    ).values("date", "is_school_day", "name")

    disabled_dates = [
        event["date"].isoformat()
        for event in school_calendar_events
        if not event["is_school_day"]
    ]
    disabled_dates_json = json.dumps(disabled_dates)

    # Final school day determination
    is_school_day = is_within_term and not is_weekend and (
        calendar_event is None or calendar_event.is_school_day
    )

    # Fetch students for the class arm
    students = Student.objects.filter(
        academic_class=class_arm.academic_class,
        class_arm=class_arm,
        active=True,
    ).select_related("user").order_by("registration_number")

    if request.method == "POST":
        if not is_school_day:
            messages.error(
                request,
                "Attendance cannot be recorded for a non-school day or out-of-term date.",
            )
            return redirect(f"{request.path}?date={attendance_date}")

        with transaction.atomic():
            for student in students:
                status = request.POST.get(f"status_{student.pk}")
                remark = request.POST.get(f"remark_{student.pk}", "").strip()

                if status not in dict(AttendanceRecord.STATUS_CHOICES):
                    continue

                AttendanceRecord.objects.update_or_create(
                    student=student,
                    academic_session=academic_session,
                    academic_term=selected_term,
                    date=attendance_date,
                    defaults={
                        "status": status,
                        "remark": remark,
                    },
                )

        messages.success(request, "Attendance saved successfully.")
        return redirect(f"{request.path}?date={attendance_date}")

    existing = AttendanceRecord.objects.filter(
        student__in=students,
        academic_session=academic_session,
        academic_term=selected_term,
        date=attendance_date,
    )
    attendance_map = {record.student_id: record for record in existing}

    rows = []
    for student in students:
        record = attendance_map.get(student.pk)
        rows.append({
            "student": student,
            "status": record.status if record else "present",
            "remark": record.remark if record else "",
        })

    context = {
        "teacher": teacher,
        "class_teacher": class_teacher,
        "class_arm": class_arm,
        "academic_session": academic_session,
        "selected_term": selected_term,
        "term_start_str": term_start_str,
        "term_end_str": term_end_str,
        "attendance_date": attendance_date,
        "rows": rows,
        "is_school_day": is_school_day,
        "calendar_event": calendar_event,
        "disabled_dates_json": disabled_dates_json,
        "is_admin": is_admin,
    }

    return render(request, "attendance/register.html", context)

@login_required
def attendance_history(request):
    user = request.user
    is_admin = user.is_superuser or (
        hasattr(user, "role") and user.role in ["admin", "superadmin"]
    )

    # 1. Resolve Target Class Arms based on permissions
    if is_admin:
        target_class_arms = ClassArm.objects.all().select_related("academic_class")
    else:
        staff = getattr(user, "staff_profile", None)
        if staff and hasattr(staff, "classteacher"):
            # If ClassTeacher maps to staff
            target_class_arms = ClassArm.objects.filter(
                classteacher__teacher=staff, classteacher__active=True
            ).select_related("academic_class")
        else:
            target_class_arms = ClassArm.objects.none()

    # 2. Get Academic Session
    academic_session = get_active_session()
    if not academic_session:
        messages.error(
            request, "No active academic session has been set by the administrator."
        )
        return redirect("dashboard")

    # 3. Read GET Filters
    selected_class_arm_id = request.GET.get("class_arm")
    selected_date_str = request.GET.get("date")

    selected_date = None
    if selected_date_str:
        try:
            selected_date = datetime.strptime(
                selected_date_str, "%Y-%m-%d"
            ).date()
        except ValueError:
            selected_date = None

    # Filter target arms for single class arm view if requested
    filtered_class_arms = target_class_arms
    if selected_class_arm_id:
        filtered_class_arms = target_class_arms.filter(
            pk=selected_class_arm_id
        )

    # 4. Build Summary Data Structure expected by history.html
    class_summary = []
    for arm in filtered_class_arms:
        arm_records = AttendanceRecord.objects.filter(
            student__class_arm=arm, academic_session=academic_session
        )
        if selected_date:
            arm_records = arm_records.filter(date=selected_date)

        present = arm_records.filter(status="present").count()
        late = arm_records.filter(status="late").count()
        absent = arm_records.filter(status="absent").count()
        excused = arm_records.filter(status="excused").count()
        total = present + late + absent + excused

        pct = round(((present + late) / total * 100), 1) if total > 0 else 0

        class_summary.append(
            {
                "class_arm": arm,
                "present": present,
                "late": late,
                "absent": absent,
                "excused": excused,
                "attendance_percentage": pct,
            }
        )

    # 5. Fetch Detailed Records for Table
    records = (
        AttendanceRecord.objects.filter(
            academic_session=academic_session,
            student__class_arm__in=target_class_arms,
        )
        .select_related(
            "student__user", "student__academic_class", "student__class_arm"
        )
        .order_by("-date", "student__registration_number")
    )

    if selected_class_arm_id:
        records = records.filter(student__class_arm_id=selected_class_arm_id)

    if selected_date:
        records = records.filter(date=selected_date)

    context = {
        "class_summary": class_summary,
        "records": records,
        "class_arms": target_class_arms,
        "selected_class_arm_id": selected_class_arm_id or "",
        "selected_date": selected_date_str or "",
        "academic_session": academic_session,
        "sessions": AcademicSession.objects.all(),
        "is_admin": is_admin,
    }

    return render(request, "attendance/history.html", context)