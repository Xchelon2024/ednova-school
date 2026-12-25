import io
import csv
from decimal import Decimal
import pandas as pd

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.students.access import visible_students
from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import (
    AcademicClass,
    AcademicSession,
    AcademicTerm,
    ClassArm,
    ClassSubject,
)
from apps.announcements.models import Announcement
from apps.attendance.models import AttendanceRecord
from apps.finance.models import Invoice, Payment
from apps.finance.services import can_access_results
from apps.results.models import Result, ResultSheet
from core.choices import GenderChoices

from .forms import (
    StudentAdmissionForm,
    StudentBulkUploadForm,
    StudentUpdateForm,
)
from .models import Student, StudentSubject
from .services import StudentAdmissionService



from django.db.models import Count, Q

User = get_user_model()


# -----------------------------------------------------------------------------
# HELPER UTILITIES
# -----------------------------------------------------------------------------


def get_active_session():
    """Helper to retrieve active AcademicSession."""
    if hasattr(AcademicSession, "is_active"):
        return AcademicSession.objects.filter(is_active=True).first()
    return AcademicSession.objects.filter(is_current=True).first()


def get_active_term(academic_session):
    """Helper to retrieve active AcademicTerm for a session."""
    if not academic_session:
        return None
    if hasattr(AcademicTerm, "is_active"):
        term = AcademicTerm.objects.filter(
            academic_session=academic_session, is_active=True
        ).first()
    else:
        term = AcademicTerm.objects.filter(
            academic_session=academic_session, is_current=True
        ).first()
    return term or AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date").first()







def auto_sync_student_subjects(student):
    """Ensures a student is linked to all active ClassSubjects for their class."""
    academic_class = student.academic_class or getattr(student.class_arm, "academic_class", None)
    if not academic_class:
        return

    class_subjects = ClassSubject.objects.filter(
        academic_class=academic_class,
        active=True,
    )
    existing_subject_ids = set(
        StudentSubject.objects.filter(student=student).values_list(
            "class_subject_id", flat=True
        )
    )

    new_mappings = [
        StudentSubject(student=student, class_subject=cs)
        for cs in class_subjects
        if cs.id not in existing_subject_ids
    ]

    if new_mappings:
        StudentSubject.objects.bulk_create(new_mappings, ignore_conflicts=True)












# -----------------------------------------------------------------------------
# STUDENT DASHBOARD & PROFILE VIEWS (STUDENTS)
# -----------------------------------------------------------------------------


@login_required
def student_dashboard(request):
    if request.user.role != User.Role.STUDENT:
        return redirect("dashboard")

    student = getattr(request.user, "student_profile", None)
    if not student:
        messages.error(request, "Student profile not found.")
        return redirect("dashboard")

    result_access_allowed = can_access_results(student)

    academic_session = get_active_session()
    current_term = get_active_term(academic_session)

    # Registered Subjects 
    

    subjects = ClassSubject.objects.filter(
        academic_class=assignment.academic_class,
        subject=assignment.subject,
    ).first()
    subject_count = subjects.count()

    # Financial Information
    invoices = Invoice.objects.filter(
        student=student,
        fee_structure__academic_session=academic_session,
    ).select_related(
        "fee_structure",
        "fee_structure__academic_term",
    )

    if current_term:
        current_invoices = invoices.filter(
            fee_structure__academic_term=current_term
        )
    else:
        current_invoices = invoices

    total_billed = sum(inv.total_amount for inv in current_invoices)
    total_paid = sum(inv.amount_paid for inv in current_invoices)
    outstanding = total_billed - total_paid

    latest_invoice = current_invoices.order_by("-issue_date", "-id").first()
    latest_payment = (
        Payment.objects.filter(
            invoice__student=student,
            invoice__in=current_invoices,
        )
        .select_related("invoice")
        .order_by("-payment_date", "-id")
        .first()
    )

    # Recent Results
    recent_results = Result.objects.filter(
        student_subject__student=student,
        result_sheet__academic_session=academic_session,
        result_sheet__published=True,
    ).select_related(
        "student_subject__class_subject__subject",
        "result_sheet__academic_term",
        "assessment",
    ).order_by(
        "-result_sheet__academic_term__start_date",
        "student_subject__class_subject__subject__name",
        "assessment__order",
    )

    if current_term:
        recent_results = recent_results.filter(
            result_sheet__academic_term=current_term
        )

    # Subject Result Summary
    result_summaries = []
    published_sheets = ResultSheet.objects.filter(
        academic_session=academic_session,
        published=True,
    )
    if current_term:
        published_sheets = published_sheets.filter(academic_term=current_term)

    results = Result.objects.filter(
        student_subject__student=student,
        result_sheet__in=published_sheets,
    ).select_related(
        "student_subject__class_subject__subject",
        "result_sheet",
        "assessment",
    )

    subject_results = {}
    for res in results:
        sub = res.student_subject.class_subject.subject
        if sub.pk not in subject_results:
            subject_results[sub.pk] = {"subject": sub, "total": Decimal("0")}
        subject_results[sub.pk]["total"] += res.score

    for data in subject_results.values():
        total = data["total"]
        if total >= 70:
            grade = "A"
        elif total >= 60:
            grade = "B"
        elif total >= 50:
            grade = "C"
        elif total >= 45:
            grade = "D"
        elif total >= 40:
            grade = "E"
        else:
            grade = "F"

        result_summaries.append({
            "subject": data["subject"],
            "total": total,
            "grade": grade,
        })

    overall_average = (
        sum(item["total"] for item in result_summaries) / len(result_summaries)
        if result_summaries
        else Decimal("0")
    )

    # Attendance Records
    attendance_records = (
        student.attendance_records.filter(
            academic_session=academic_session,
            academic_term=current_term,
        )
        if academic_session and current_term
        else AttendanceRecord.objects.none()
    )

    attendance_present = attendance_records.filter(status="present").count()
    attendance_absent = attendance_records.filter(status="absent").count()
    attendance_late = attendance_records.filter(status="late").count()
    attendance_excused = attendance_records.filter(status="excused").count()
    attendance_total = attendance_records.count()

    attendance_percentage = (
        ((attendance_present + attendance_late) / attendance_total) * 100
        if attendance_total
        else 0
    )

    # Announcements
    announcements = Announcement.objects.filter(published=True).order_by(
        "-publish_date"
    )[:5]

    context = {
        "student": student,
        "academic_session": academic_session,
        "current_term": current_term,
        "subjects": subjects,
        "subject_count": subject_count,
        "invoices": current_invoices,
        "total_billed": total_billed,
        "total_paid": total_paid,
        "outstanding": outstanding,
        "recent_results": recent_results,
        "result_summaries": result_summaries,
        "overall_average": overall_average,
        "latest_invoice": latest_invoice,
        "latest_payment": latest_payment,
        "result_access_allowed": result_access_allowed,
        "attendance_present": attendance_present,
        "attendance_absent": attendance_absent,
        "attendance_late": attendance_late,
        "attendance_excused": attendance_excused,
        "attendance_total": attendance_total,
        "attendance_percentage": attendance_percentage,
        "announcements": announcements,
    }

    return render(request, "students/dashboard.html", context)


@login_required
def student_profile(request):
    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "academic_session",
            "academic_class",
            "class_arm",
        ),
        user=request.user,
    )
    return render(request, "students/profile.html", {"student": student})


@login_required
def student_results(request):
    student = get_object_or_404(
        Student.objects.select_related("user", "academic_class", "class_arm"),
        user=request.user,
    )

    if not can_access_results(student):
        messages.warning(
            request,
            "Result access is currently restricted. Please contact the school accounts office.",
        )
        return redirect("students:dashboard")

    academic_session = get_active_session()
    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")

    selected_term_id = request.GET.get("term")
    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm,
            pk=selected_term_id,
            academic_session=academic_session,
        )
    else:
        selected_term = terms.filter(is_current=True).first() or terms.first()

    results = Result.objects.filter(
        student_subject__student=student,
        result_sheet__academic_session=academic_session,
        result_sheet__academic_term=selected_term,
        result_sheet__published=True,
    ).select_related(
        "student_subject__class_subject__subject",
        "assessment",
    )

    subjects = {}
    for res in results:
        sub = res.student_subject.class_subject.subject
        if sub.pk not in subjects:
            subjects[sub.pk] = {"subject": sub, "total": 0}
        subjects[sub.pk]["total"] += res.score

    result_rows = list(subjects.values())

    context = {
        "student": student,
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,
        "result_rows": result_rows,
    }

    return render(request, "students/results.html", context)


# -----------------------------------------------------------------------------
# MANAGEMENT & ADMIN VIEWS (STAFF / ADMIN ONLY)
# -----------------------------------------------------------------------------




@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER])
def student_detail(request, pk):
    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "academic_class",
            "class_arm",
            "academic_session",
        ).prefetch_related("subjects__class_subject__subject").filter(pk__in=visible_students(request.user)),
        pk=pk,
    )

    academic_session = get_active_session()
    current_term = get_active_term(academic_session)

    current_invoices = Invoice.objects.none()
    total_billed = Decimal("0")
    total_paid = Decimal("0")
    outstanding = Decimal("0")

    if academic_session and current_term:
        current_invoices = (
            Invoice.objects.filter(
                student=student,
                fee_structure__academic_session=academic_session,
                fee_structure__academic_term=current_term,
            )
            .select_related(
                "fee_structure",
                "fee_structure__academic_term",
                "fee_structure__academic_class",
            )
            .prefetch_related("payments")
            .order_by("-issue_date", "-id")
        )

        total_billed = sum(inv.total_amount for inv in current_invoices)
        total_paid = sum(inv.amount_paid for inv in current_invoices)
        outstanding = total_billed - total_paid

    context = {
        "student": student,
        "academic_session": academic_session,
        "current_term": current_term,
        "current_invoices": current_invoices,
        "total_billed": total_billed,
        "total_paid": total_paid,
        "outstanding": outstanding,
    }

    return render(request, "students/detail.html", context)









@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER])
def student_list(request):
    academic_session = get_active_session()
    selected_class_id = request.GET.get("class_id", "").strip()
    selected_arm_id = request.GET.get("arm_id", "").strip()

    # 1. Fetch all classes with total student counts for the sidebar
    classes = AcademicClass.objects.annotate(
        student_count=Count("student", filter=Q(student__in=visible_students(request.user)))
    ).order_by("name")

    total_students_count = visible_students(request.user).count()

    # 2. Base student queryset
    students = visible_students(request.user).select_related(
        "user", "academic_class", "class_arm"
    ).order_by("user__first_name", "user__last_name")

    selected_class = None
    class_arms = ClassArm.objects.none()

    # 3. Filter by selected Academic Class
    if selected_class_id.isdigit():
        selected_class = classes.filter(pk=int(selected_class_id)).first()
        if selected_class:
            students = students.filter(academic_class=selected_class)
            class_arms = ClassArm.objects.filter(academic_class=selected_class).order_by("name")

            # Optional secondary filter by Class Arm
            if selected_arm_id.isdigit():
                students = students.filter(class_arm_id=int(selected_arm_id))

    context = {
        "students": students,
        "classes": classes,
        "selected_class": selected_class,
        "class_arms": class_arms,
        "selected_arm_id": selected_arm_id,
        "total_students_count": total_students_count,
        "academic_session": academic_session,
    }
    return render(request, "students/student_list.html", context)













@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def admit_student(request):
    if request.method == "POST":
        form = StudentAdmissionForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                student = StudentAdmissionService.admit(**form.cleaned_data)
                # Auto-assign class subjects to new student
                auto_sync_student_subjects(student)

            messages.success(request, f"Student {student.full_name} admitted successfully.")
            return redirect("students:student_list")
    else:
        form = StudentAdmissionForm()

    return render(request, "students/admission.html", {"form": form})





@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def student_update(request, pk):
    student = get_object_or_404(
        Student.objects.select_related("user"),
        pk=pk,
    )

    if request.method == "POST":
        form = StudentUpdateForm(
            request.POST, request.FILES, instance=student
        )
        if form.is_valid():
            form.save()

            user = student.user
            user.first_name = form.cleaned_data["first_name"]
            user.last_name = form.cleaned_data["last_name"]
            user.email = form.cleaned_data["email"]
            user.save()

            messages.success(request, "Student details updated successfully.")
            return redirect("students:student_detail", pk=student.pk)
    else:
        form = StudentUpdateForm(instance=student)
        form.fields["first_name"].initial = student.user.first_name
        form.fields["last_name"].initial = student.user.last_name
        form.fields["email"].initial = student.user.email

    return render(
        request,
        "students/update_2.html",
        {"form": form, "student": student},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def bulk_upload_students(request):
    if request.method == "POST":
        form = StudentBulkUploadForm(request.POST, request.FILES)

        if form.is_valid():
            uploaded_file = request.FILES["file"]
            academic_class = form.cleaned_data["academic_class"]
            class_arm = form.cleaned_data["class_arm"]

            academic_session = get_active_session()
            if not academic_session:
                messages.error(request, "No active academic session has been set.")
                return redirect("students:bulk_upload")

            if class_arm.academic_class_id != academic_class.id:
                messages.error(
                    request,
                    "The selected class arm does not belong to the selected academic class.",
                )
                return redirect("students:bulk_upload")

            try:
                if uploaded_file.name.lower().endswith(".csv"):
                    df = pd.read_csv(uploaded_file)
                else:
                    df = pd.read_excel(uploaded_file)
            except Exception as e:
                messages.error(request, f"Could not read file: {str(e)}")
                return redirect("students:bulk_upload")

            df.columns = [str(col).strip().lower() for col in df.columns]

            required_columns = {
                "first_name", "last_name", "email", "date_of_birth",
                "gender", "address", "guardian_name", "guardian_phone",
                "guardian_relationship",
            }
            missing_columns = required_columns - set(df.columns)

            if missing_columns:
                messages.error(
                    request,
                    f"Missing required columns: {', '.join(sorted(missing_columns))}",
                )
                return redirect("students:bulk_upload")

            success_count = 0
            errors = []

            for index, row in df.iterrows():
                row_number = index + 2

                try:
                    def clean(val):
                        if pd.isna(val):
                            return ""
                        return str(val).strip()

                    first_name = clean(row.get("first_name"))
                    last_name = clean(row.get("last_name"))
                    email = clean(row.get("email"))
                    date_of_birth = clean(row.get("date_of_birth"))
                    gender = clean(row.get("gender")).upper()
                    address = clean(row.get("address"))
                    state_of_origin = clean(row.get("state_of_origin"))
                    local_government = clean(row.get("local_government"))
                    blood_group = clean(row.get("blood_group"))
                    genotype = clean(row.get("genotype"))
                    religion = clean(row.get("religion"))
                    guardian_name = clean(row.get("guardian_name"))
                    guardian_phone = clean(row.get("guardian_phone"))
                    guardian_email = clean(row.get("guardian_email"))
                    guardian_address = clean(row.get("guardian_address"))
                    guardian_relationship = clean(row.get("guardian_relationship"))

                    required_values = {
                        "first_name": first_name,
                        "last_name": last_name,
                        "email": email,
                        "date_of_birth": date_of_birth,
                        "gender": gender,
                        "address": address,
                        "guardian_name": guardian_name,
                        "guardian_phone": guardian_phone,
                        "guardian_relationship": guardian_relationship,
                    }

                    missing = [f for f, v in required_values.items() if not v]
                    if missing:
                        raise ValueError(f"Missing: {', '.join(missing)}")

                    parsed_date = pd.to_datetime(date_of_birth, errors="coerce")
                    if pd.isna(parsed_date):
                        raise ValueError("Invalid date of birth format.")
                    date_of_birth = parsed_date.date()

                    if User.objects.filter(email__iexact=email).exists():
                        raise ValueError(f"Email '{email}' already exists.")

                    valid_genders = [c[0] for c in GenderChoices.choices]
                    if gender not in valid_genders:
                        raise ValueError(
                            f"Invalid gender '{gender}'. Options: {', '.join(valid_genders)}"
                        )

                    with transaction.atomic():
                        new_student = StudentAdmissionService.admit(
                            email=email,
                            first_name=first_name,
                            last_name=last_name,
                            admission_date=timezone.localdate(),
                            academic_session=academic_session,
                            academic_class=academic_class,
                            class_arm=class_arm,
                            date_of_birth=date_of_birth,
                            gender=gender,
                            address=address,
                            state_of_origin=state_of_origin,
                            local_government=local_government,
                            blood_group=blood_group,
                            genotype=genotype,
                            religion=religion,
                            guardian_name=guardian_name,
                            guardian_phone=guardian_phone,
                            guardian_email=guardian_email,
                            guardian_address=guardian_address,
                            guardian_relationship=guardian_relationship,
                        )
                        # Auto-sync class subjects for new student
                        auto_sync_student_subjects(new_student)

                    success_count += 1

                except Exception as e:
                    errors.append(f"Row {row_number}: {str(e)}")

            if success_count:
                messages.success(
                    request, f"Successfully imported {success_count} student(s)."
                )

            if errors:
                for error in errors[:10]:
                    messages.warning(request, error)
                if len(errors) > 10:
                    messages.warning(
                        request, f"...and {len(errors) - 10} more error(s)."
                    )

            return redirect("students:bulk_upload")

    else:
        form = StudentBulkUploadForm()

    return render(request, "students/bulk_upload.html", {"form": form})


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def download_student_template(request):
    sample_data = [
        {
            "first_name": "Ayo",
            "last_name": "Akinsola",
            "email": "ayo.2026@example.com",
            "date_of_birth": "2012-05-14",
            "gender": "Male",
            "address": "12 Challenge Road, Ibadan",
            "state_of_origin": "Oyo",
            "local_government": "Ibadan South West",
            "blood_group": "O+",
            "genotype": "AA",
            "religion": "Christianity",
            "guardian_name": "Mr. Tunde Akinsola",
            "guardian_phone": "08012345678",
            "guardian_email": "tunde@example.com",
            "guardian_address": "12 Challenge Road, Ibadan",
            "guardian_relationship": "Father",
        },
        {
            "first_name": "Fatima",
            "last_name": "Bello",
            "email": "fatima.2026@example.com",
            "date_of_birth": "2013-02-20",
            "gender": "Female",
            "address": "25 Mokola Street, Ibadan",
            "state_of_origin": "Oyo",
            "local_government": "Ibadan North",
            "blood_group": "A+",
            "genotype": "AS",
            "religion": "Islam",
            "guardian_name": "Mrs. Aisha Bello",
            "guardian_phone": "08087654321",
            "guardian_email": "aisha@example.com",
            "guardian_address": "25 Mokola Street, Ibadan",
            "guardian_relationship": "Mother",
        },
    ]

    df = pd.DataFrame(sample_data)
    buffer = io.BytesIO()

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Students")

    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        'attachment; filename="student_bulk_upload_template.xlsx"'
    )

    return response
