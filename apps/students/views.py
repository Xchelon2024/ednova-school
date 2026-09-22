from django.shortcuts import render, redirect
from django.shortcuts import get_object_or_404, render
from .forms import StudentAdmissionForm, StudentUpdateForm
from .services import StudentAdmissionService
from .models import Student
from django.contrib.auth.decorators import login_required
from apps.accounts.models import User
from apps.results.models import Result
from apps.academics.models import AcademicSession, AcademicTerm
from apps.results.models import Result, ResultSheet
from decimal import Decimal
from apps.finance.models import Invoice, Payment
from collections import OrderedDict
from apps.finance.services import can_access_results

from apps.attendance.models import AttendanceRecord
from apps.announcements.models import Announcement


from django.contrib import messages
from django.contrib.auth import get_user_model

from django.db import transaction

from apps.academics.models import AcademicClass, ClassArm
from .forms import StudentBulkUploadForm


import csv


import io
import pandas as pd
from django.db import transaction
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.utils import timezone


from core.choices import GenderChoices
# Import StudentAdmissionService from your service module
# from .services import StudentAdmissionService






@login_required
def student_dashboard(request):

    if request.user.role != User.Role.STUDENT:
        return redirect("dashboard")

    student = request.user.student_profile
    result_access_allowed = can_access_results(student)

 

    # -------------------------------------------------
    # ACTIVE ACADEMIC SESSION
    # -------------------------------------------------

    academic_session = AcademicSession.objects.filter(
        is_current=True
    ).first()

    


    # -------------------------------------------------
    # ACTIVE ACADEMIC TERM
    # -------------------------------------------------

    current_term = AcademicTerm.objects.filter(
        academic_session=academic_session,
        is_current=True,
    ).first()
    # -------------------------------------------------
    # CURRENT TERM
    # -------------------------------------------------

    current_term = AcademicTerm.objects.filter(
        academic_session=academic_session,
        is_current=True,
    ).first()


    # -------------------------------------------------
    # REGISTERED SUBJECTS
    # -------------------------------------------------

    subjects = student.subjects.select_related(
        "class_subject",
    )

    subject_count = subjects.count()


    # -------------------------------------------------
    # FINANCE
    # -------------------------------------------------

    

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

    total_billed = sum(
        invoice.total_amount
        for invoice in current_invoices
    )

    total_paid = sum(
        invoice.amount_paid
        for invoice in current_invoices
    )

    outstanding = total_billed - total_paid

    # -------------------------------------------------
    # LATEST FINANCIAL RECORDS
    # -------------------------------------------------

    latest_invoice = current_invoices.order_by(
        "-issue_date",
        "-id",
    ).first()

    latest_payment = (
        Payment.objects.filter(
            invoice__student=student,
            invoice__in=current_invoices,
        )
        .select_related(
            "invoice",
        )
        .order_by(
            "-payment_date",
            "-id",
        )
        .first()
    )



    # -------------------------------------------------
    # CURRENT TERM RESULTS
    # -------------------------------------------------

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

    # -------------------------------------------------
    # SUBJECT RESULT SUMMARY
    # -------------------------------------------------

    result_summaries = []

    published_sheets = ResultSheet.objects.filter(
        academic_session=academic_session,
        published=True,
    )

    if current_term:
        published_sheets = published_sheets.filter(
            academic_term=current_term
        )

    results = Result.objects.filter(
        student_subject__student=student,
        result_sheet__in=published_sheets,
    ).select_related(
        "student_subject__class_subject__subject",
        "result_sheet",
        "assessment",
    )

    subject_results = {}

    for result in results:

        subject = (
            result.student_subject
            .class_subject
            .subject
        )

        subject_id = subject.pk

        if subject_id not in subject_results:
            subject_results[subject_id] = {
                "subject": subject,
                "total": Decimal("0"),
            }

        subject_results[subject_id]["total"] += result.score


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


    # -------------------------------------------------
    # OVERALL AVERAGE
    # -------------------------------------------------

    if result_summaries:
        overall_average = (
            sum(
                item["total"]
                for item in result_summaries
            )
            / len(result_summaries)
        )
    else:
        overall_average = Decimal("0")

    # =====================================================
    # ATTENDANCE SUMMARY
    # =====================================================

    attendance_records = (
        student.attendance_records.filter(
            academic_session=academic_session,
            academic_term=current_term,
        )
        if academic_session and current_term
        else AttendanceRecord.objects.none()
    )

    attendance_present = attendance_records.filter(
        status="present"
    ).count()

    attendance_absent = attendance_records.filter(
        status="absent"
    ).count()

    attendance_late = attendance_records.filter(
        status="late"
    ).count()

    attendance_excused = attendance_records.filter(
        status="excused"
    ).count()

    attendance_total = attendance_records.count()

    attendance_percentage = (
        (
            (attendance_present + attendance_late)
            / attendance_total
        ) * 100
        if attendance_total
        else 0
    )

    # -----------------------------
    # ANNOUNCEMENTS
    # -----------------------------

    announcements = (
        Announcement.objects
        .filter(published=True)
        .order_by("-publish_date")[:5]
    )


    # -------------------------------------------------
    # CONTEXT
    # -------------------------------------------------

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

    return render(
        request,
        "students/dashboard.html",
        context,
    )






def student_detail(request, pk):
    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "academic_class",
            "class_arm",
            "academic_session",
        ).prefetch_related(
            "subjects__class_subject__subject"
        ),
        pk=pk,
    )

    return render(
        request,
        "students/detail.html",
        {
            "student": student,
        },
    )


@login_required
def student_detail(request, pk):
    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "academic_class",
            "class_arm",
            "academic_session",
        ).prefetch_related(
            "subjects__class_subject__subject"
        ),
        pk=pk,
    )

    # ---------------------------------------------
    # ACTIVE SESSION & TERM
    # ---------------------------------------------

    academic_session = AcademicSession.objects.filter(
        is_current=True
    ).first()

    current_term = None

    if academic_session:
        current_term = AcademicTerm.objects.filter(
            academic_session=academic_session,
            is_current=True,
        ).first()

    # ---------------------------------------------
    # CURRENT TERM FINANCIAL STATUS
    # ---------------------------------------------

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
            .prefetch_related(
                "payments",
            )
            .order_by(
                "-issue_date",
                "-id",
            )
        )

        total_billed = sum(
            invoice.total_amount
            for invoice in current_invoices
        )

        total_paid = sum(
            invoice.amount_paid
            for invoice in current_invoices
        )

        outstanding = total_billed - total_paid

    context = {
        "student": student,

        # Finance
        "academic_session": academic_session,
        "current_term": current_term,
        "current_invoices": current_invoices,
        "total_billed": total_billed,
        "total_paid": total_paid,
        "outstanding": outstanding,
    }

    return render(
        request,
        "students/detail.html",
        context,
    )
def admit_student(request):

    if request.method == "POST":

        form = StudentAdmissionForm(request.POST, request.FILES)

        if form.is_valid():

            StudentAdmissionService.admit(
                **form.cleaned_data,
            )

            return redirect("students:student_list")

    else:

        form = StudentAdmissionForm()

    return render(
        request,
        "students/admission.html",
        {
            "form": form,
        },
    )



def student_list(request):

    students = Student.objects.select_related(
        "user",
        "academic_class",
        "class_arm",
    )

    return render(
        request,
        "students/student_list.html",
        {
            "students": students,
        },
    )



# views.py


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

    return render(
        request,
        "students/profile.html",
        {
            "student": student,
        },
    )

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
def student_results(request):

    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "academic_class",
            "class_arm",
        ),
        user=request.user,
    )

    
    if not can_access_results(student):
        messages.warning(
        request,
        "Result access is currently restricted. Please contact the school accounts office.",)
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
        selected_term = terms.filter(
            is_current=True
        ).first() or terms.first()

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

    for result in results:

        subject = result.student_subject.class_subject.subject

        if subject.pk not in subjects:
            subjects[subject.pk] = {
                "subject": subject,
                "total": 0,
            }

        subjects[subject.pk]["total"] += result.score

    result_rows = list(subjects.values())

    

    context = {
        "student": student,
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,
        "result_rows": result_rows,
    }

    return render(
        request,
        "students/results.html",
        context,
    )




@login_required
def student_update(request, pk):

    student = get_object_or_404(
        Student.objects.select_related("user"),
        pk=pk,
    )

    if request.method == "POST":

        form = StudentUpdateForm(
            request.POST,
            request.FILES,
            instance=student,
        )

        if form.is_valid():

            form.save()

            user = student.user

            user.first_name = form.cleaned_data["first_name"]
            user.last_name = form.cleaned_data["last_name"]
            user.email = form.cleaned_data["email"]

            user.save()

            messages.success(
                request,
                "Student details updated successfully.",
            )

            return redirect(
                "students:student_detail",
                pk=student.pk,
            )

    else:

        form = StudentUpdateForm(
            instance=student
        )

        form.fields["first_name"].initial = (
            student.user.first_name
        )

        form.fields["last_name"].initial = (
            student.user.last_name
        )

        form.fields["email"].initial = (
            student.user.email
        )

    return render(
        request,
        "students/update.html",
        {
            "form": form,
            "student": student,
        },
    )



User = get_user_model()









@login_required
def bulk_upload_students(request):
    if request.method == "POST":
        form = StudentBulkUploadForm(request.POST, request.FILES)

        if form.is_valid():
            uploaded_file = request.FILES["file"]
            academic_class = form.cleaned_data["academic_class"]
            class_arm = form.cleaned_data["class_arm"]

            academic_session = AcademicSession.objects.filter(is_current=True).first()
            if not academic_session:
                messages.error(request, "No active academic session has been set.")
                return redirect("students:bulk_upload")

            if class_arm.academic_class_id != academic_class.id:
                messages.error(
                    request,
                    "The selected class arm does not belong to the selected academic class."
                )
                return redirect("students:bulk_upload")

            # Read CSV / Excel
            try:
                if uploaded_file.name.lower().endswith(".csv"):
                    df = pd.read_csv(uploaded_file)
                else:
                    df = pd.read_excel(uploaded_file)
            except Exception as e:
                messages.error(request, f"Could not read file: {str(e)}")
                return redirect("students:bulk_upload")

            # Standardize columns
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
                    f"Missing required columns: {', '.join(sorted(missing_columns))}"
                )
                return redirect("students:bulk_upload")

            success_count = 0
            errors = []

            for index, row in df.iterrows():
                row_number = index + 2  # Account for header row in Excel/CSV

                try:
                    def clean(val):
                        if pd.isna(val):
                            return ""
                        return str(val).strip()

                    first_name = clean(row.get("first_name"))
                    last_name = clean(row.get("last_name"))
                    email = clean(row.get("email"))
                    date_of_birth = clean(row.get("date_of_birth"))
                    gender = clean(row.get("gender")).upper()  # Converts 'Male', 'male', ' MALE ' -> 'MALE'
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

                    # Field validation checks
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

                    # Wrap individual student insertion in atomic block
                    with transaction.atomic():
                        StudentAdmissionService.admit(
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
                    success_count += 1

                except Exception as e:
                    errors.append(f"Row {row_number}: {str(e)}")

            if success_count:
                messages.success(request, f"Successfully imported {success_count} student(s).")

            if errors:
                for error in errors[:10]:
                    messages.warning(request, error)
                if len(errors) > 10:
                    messages.warning(request, f"...and {len(errors) - 10} more error(s).")

            return redirect("students:bulk_upload")

    else:
        form = StudentBulkUploadForm()

    return render(request, "students/bulk_upload.html", {"form": form})

























@login_required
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

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl",
    ) as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="Students",
        )

    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )

    response["Content-Disposition"] = (
        'attachment; filename="student_bulk_upload_template.xlsx"'
    )

    return response