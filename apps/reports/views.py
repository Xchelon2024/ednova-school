import base64
from decimal import Decimal
from io import BytesIO
import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views import View
from django.views.decorators.http import require_POST
from xhtml2pdf import pisa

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
from apps.finance.models import Invoice, ResultAccessControl
from apps.finance.services import can_access_results
from apps.results.models import (
    AssessmentType,
    ClassTeacherComment,
    DomainAssessment,
    Result,
    ResultSheet,
    StudentDomainAssessment,
)
from apps.results.report_utils import RATING_SCALE, get_domain_ratings
from apps.staff.models import ClassTeacher, Staff, TeacherSubject
from apps.students.models import Student
from core.models import School



# -----------------------------------------------------------------------------
# HELPER UTILITIES
# -----------------------------------------------------------------------------

def image_data_uri(image_field):
    """Embed an uploaded image in HTML/PDF context as a Base64 URI."""
    if not image_field:
        return ""
    try:
        with image_field.open("rb") as f:
            data = base64.b64encode(f.read()).decode()
    except Exception:
        return ""
    mime = mimetypes.guess_type(image_field.name)[0] or "image/jpeg"
    return f"data:{mime};base64,{data}"


def grade_for(percentage):
    """Utility to return standard grade and qualitative remark based on percentage score."""
    if percentage >= 70:
        return "A", "Distinction"
    if percentage >= 60:
        return "B", "Very Good"
    if percentage >= 50:
        return "C", "Credit"
    if percentage >= 45:
        return "D", "Pass"
    if percentage >= 40:
        return "E", "Pass"
    return "F", "Fail"


# =============================================================================
# REPORT CARD DASHBOARD & RESULT ACCESS CONTROL
# =============================================================================

@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER])
def report_card_dashboard(request):
    session = (
        AcademicSession.objects.filter(is_current=True).first()
        or AcademicSession.objects.filter(is_active=True).first()
        or AcademicSession.objects.last()
    )

    term = (
        AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
        or AcademicTerm.objects.filter(academic_session=session, is_active=True).first()
        or AcademicTerm.objects.filter(academic_session=session).last()
    )

    if not term:
        messages.error(request, "No active academic term has been set.")
        return redirect("dashboard")

    class_arms = ClassArm.objects.select_related("academic_class").order_by(
        "academic_class__name", "name"
    )

    class_data = []
    total_students = 0
    fully_paid = 0
    partial = 0
    unpaid = 0

    for class_arm in class_arms:
        students = Student.objects.filter(
            class_arm=class_arm,
            active=True,
        ).select_related("user", "class_arm", "class_arm__academic_class").order_by("registration_number")

        student_rows = []

        for student in students:
            invoices = Invoice.objects.filter(
                student=student,
                fee_structure__academic_session=session,
                fee_structure__academic_term=term,
            )

            total_billed = sum(inv.total_amount for inv in invoices)
            total_paid = sum(inv.amount_paid for inv in invoices)
            balance = total_billed - total_paid

            if total_billed <= 0 or total_paid <= 0:
                financial_status = "Unpaid"
                financial_class = "danger"
                unpaid += 1
            elif total_paid >= total_billed:
                financial_status = "Fully Paid"
                financial_class = "success"
                fully_paid += 1
            else:
                financial_status = "Partial"
                financial_class = "warning"
                partial += 1

            control = getattr(student, "result_access_control", None)
            access_blocked = control.blocked if control else False

            student_rows.append({
                "student": student,
                "total_billed": total_billed,
                "total_paid": total_paid,
                "balance": balance,
                "financial_status": financial_status,
                "financial_class": financial_class,
                "access_blocked": access_blocked,
                "access_reason": control.reason if control else "",
            })

        class_data.append({
            "class_arm": class_arm,
            "students": student_rows,
            "student_count": len(student_rows),
        })

        total_students += len(student_rows)

    context = {
        "session": session,
        "term": term,
        "class_data": class_data,
        "total_students": total_students,
        "fully_paid": fully_paid,
        "partial": partial,
        "unpaid": unpaid,
    }

    return render(request, "reports/report_card_dashboard.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
@require_POST
def toggle_result_access(request, student_id):
    student = get_object_or_404(Student.objects.select_related("user"), pk=student_id)
    control, created = ResultAccessControl.objects.get_or_create(student=student)

    action = request.POST.get("action")

    if action == "block":
        control.blocked = True
        control.reason = request.POST.get("reason", "").strip() or "Outstanding school fees."
        control.save()
        messages.success(request, f"Result access blocked for {student.full_name}.")
    elif action == "allow":
        control.blocked = False
        control.reason = ""
        control.save()
        messages.success(request, f"Result access restored for {student.full_name}.")

    return redirect("reports:report_card_dashboard")

from django.db import transaction
from django.urls import reverse

@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
@require_POST
def bulk_toggle_result_access(request, class_arm_id):
    class_arm = get_object_or_404(
        ClassArm.objects.select_related("academic_class"), pk=class_arm_id
    )
    action = request.POST.get("action")  # "block" or "allow"
    scope = request.POST.get("scope", "all")  # "all", "owing", or "selected"
    reason = request.POST.get("reason", "").strip() or "Outstanding school fees."

    students_qs = Student.objects.filter(class_arm=class_arm, active=True)

    if scope == "selected":
        selected_ids = [
            int(sid) for sid in request.POST.getlist("student_ids") if sid.isdigit()
        ]
        if not selected_ids:
            messages.warning(request, "No students were selected.")
            return redirect(f"{reverse('reports:report_card_dashboard')}?arm={class_arm.id}")
        students_qs = students_qs.filter(pk__in=selected_ids)

    elif scope == "owing":
        session = (
            AcademicSession.objects.filter(is_current=True).first()
            or AcademicSession.objects.filter(is_active=True).first()
            or AcademicSession.objects.last()
        )
        term = (
            AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
            or AcademicTerm.objects.filter(academic_session=session, is_active=True).first()
            or AcademicTerm.objects.filter(academic_session=session).last()
        )
        owing_ids = []
        for student in students_qs:
            invoices = Invoice.objects.filter(
                student=student,
                fee_structure__academic_session=session,
                fee_structure__academic_term=term,
            )
            total_billed = sum(inv.total_amount for inv in invoices)
            total_paid = sum(inv.amount_paid for inv in invoices)
            if total_billed <= 0 or total_paid < total_billed:
                owing_ids.append(student.id)
        students_qs = students_qs.filter(pk__in=owing_ids)

    target_students = list(students_qs)
    if not target_students:
        messages.info(
            request,
            f"No matching students found in {class_arm.academic_class.name} {class_arm.name}.",
        )
        return redirect(f"{reverse('reports:report_card_dashboard')}?arm={class_arm.id}")

    with transaction.atomic():
        for student in target_students:
            control, _ = ResultAccessControl.objects.get_or_create(student=student)
            if action == "block":
                control.blocked = True
                control.reason = reason
            elif action == "allow":
                control.blocked = False
                control.reason = ""
            control.save()

    verb = "restricted" if action == "block" else "restored"
    messages.success(
        request,
        f"Result access {verb} for {len(target_students)} student(s) in "
        f"{class_arm.academic_class.name} {class_arm.name}.",
    )
    return redirect(f"{reverse('reports:report_card_dashboard')}?arm={class_arm.id}")



    


# =============================================================================
# INDIVIDUAL STUDENT REPORT CARD VIEW
# =============================================================================

@login_required
def student_report(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related("user", "class_arm", "class_arm__academic_class"),
        pk=student_id,
    )

    is_admin = request.user.role in [User.Role.ADMIN, User.Role.SUPER_ADMIN]
    is_teacher = request.user.role == User.Role.TEACHER

    # Students can only view their own report card
    if not (is_admin or is_teacher) and student.user_id != request.user.id:
        raise PermissionDenied

    # Access control verification for student view
    if not is_admin and not can_access_results(student):
        messages.warning(
            request,
            "Your result access has been restricted. Please contact the school accounts office.",
        )
        return redirect("students:dashboard")

    session_id = request.GET.get("session")
    term_id = request.GET.get("term")

    if session_id and session_id.isdigit():
        session = AcademicSession.objects.filter(pk=session_id).first()
    else:
        session = (
            AcademicSession.objects.filter(is_current=True).first()
            or AcademicSession.objects.filter(is_active=True).first()
            or AcademicSession.objects.last()
        )

    if term_id and term_id.isdigit():
        term = AcademicTerm.objects.filter(pk=term_id).first()
    else:
        term = (
            AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
            if session
            else None
        ) or (
            AcademicTerm.objects.filter(academic_session=session).first()
            if session
            else AcademicTerm.objects.first()
        )

    if not session or not term:
        messages.error(request, "No valid academic session or term found.")
        return redirect("reports:report_card_dashboard")

    assessments = list(AssessmentType.objects.filter(active=True).order_by("order"))

    results = Result.objects.filter(
        student_subject__student=student,
        result_sheet__academic_session=session,
        result_sheet__academic_term=term,
    ).select_related(
        "student_subject__class_subject__subject",
        "assessment",
    ).order_by("student_subject__class_subject__subject__name", "assessment__order")

    if not is_admin:
        results = results.filter(result_sheet__published=True)

    subject_map = {}
    for res in results:
        subject = res.student_subject.class_subject.subject
        if subject.id not in subject_map:
            subject_map[subject.id] = {
                "subject": subject,
                "scores": {},
                "total": Decimal("0"),
            }
        subject_map[subject.id]["scores"][res.assessment_id] = res.score
        subject_map[subject.id]["total"] += res.score

    max_total = sum(getattr(asm, "score", 100) for asm in assessments) or 100

    report_rows = []
    for data in subject_map.values():
        cells = [
            {
                "assessment": assessment,
                "score": data["scores"].get(assessment.id, "-"),
            }
            for assessment in assessments
        ]

        total = data["total"]
        average = (float(total) / max_total * 100) if max_total else 0
        grade, remark = grade_for(average)

        report_rows.append({
            "subject": data["subject"],
            "cells": cells,
            "total": total,
            "average": round(average, 2),
            "grade": grade,
            "remark": remark,
        })

    overall_total = sum(row["total"] for row in report_rows)
    overall_average = (float(overall_total) / len(report_rows)) if report_rows else 0

    # Class Position Calculation
    class_students = Student.objects.filter(class_arm=student.class_arm, active=True)
    class_population = class_students.count()

    aggregated_averages = (
        Result.objects.filter(
            student_subject__student__class_arm=student.class_arm,
            result_sheet__academic_session=session,
            result_sheet__academic_term=term,
            result_sheet__published=True,
        )
        .values("student_subject__student")
        .annotate(
            total_score=Sum("score"),
            subject_count=Count("student_subject__class_subject__subject", distinct=True),
        )
    )

    student_ranks = []
    for item in aggregated_averages:
        avg = item["total_score"] / item["subject_count"] if item["subject_count"] else 0
        student_ranks.append({
            "student_id": item["student_subject__student"],
            "average": float(avg),
        })

    student_ranks.sort(key=lambda x: x["average"], reverse=True)

    student_position = None
    rank = 0
    previous_average = None
    for index, item in enumerate(student_ranks):
        if item["average"] != previous_average:
            rank = index + 1
            previous_average = item["average"]
        if item["student_id"] == student.id:
            student_position = rank
            break

    # Attendance Data
    attendance_records = AttendanceRecord.objects.filter(
        student=student,
        academic_session=session,
        academic_term=term,
    )
    days_present = attendance_records.filter(status="present").count()
    days_absent = attendance_records.filter(status="absent").count()
    times_late = attendance_records.filter(status="late").count()
    school_days = attendance_records.count()

    # Domains Rating Resolution
    domain_data = get_domain_ratings([student], session, term).get(
        student.id, {"affective": {}, "psychomotor": {}}
    )

    # Class Teacher Comment
    comment_obj = ClassTeacherComment.objects.filter(
        student=student, academic_session=session, academic_term=term
    ).first()
    teacher_remark = comment_obj.comment if comment_obj else ""

    context = {
        "student": student,
        "session": session,
        "term": term,
        "all_sessions": AcademicSession.objects.all(),
        "all_terms": AcademicTerm.objects.all(),
        "assessments": assessments,
        "report_rows": report_rows,
        "overall_total": overall_total,
        "overall_average": round(overall_average, 2),
        "student_position": student_position or "N/A",
        "class_population": class_population,
        "school_days": school_days,
        "days_present": days_present,
        "days_absent": days_absent,
        "times_late": times_late,
        "affective_ratings": domain_data["affective"],
        "psychomotor_ratings": domain_data["psychomotor"],
        "rating_scale": RATING_SCALE,
        "teacher_remark": teacher_remark,
    }

    return render(request, "students/report_card.html", context)


# =============================================================================
# BULK CLASS REPORT PDF GENERATION
# =============================================================================

@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER])
def generate_bulk_class_report_pdf(request, class_arm_id, session_id, term_id):
    class_arm = get_object_or_404(ClassArm, id=class_arm_id)
    session = get_object_or_404(AcademicSession, id=session_id)
    term = get_object_or_404(AcademicTerm, id=term_id)

    is_admin = request.user.role in [User.Role.ADMIN, User.Role.SUPER_ADMIN]
    is_class_teacher = ClassTeacher.objects.filter(
        teacher__user=request.user, class_arm=class_arm, active=True
    ).exists()

    if not (is_admin or is_class_teacher):
        raise PermissionDenied

    students = (
        Student.objects.filter(class_arm=class_arm, active=True)
        .select_related("user", "class_arm", "class_arm__academic_class")
        .order_by("user__last_name", "user__first_name")
    )
    class_population = students.count()

    assessments = list(AssessmentType.objects.filter(active=True).order_by("order"))
    max_total = sum(getattr(asm, "score", 100) for asm in assessments) or 100

    school_info = School.objects.order_by("id").first()
    logo_uri = image_data_uri(school_info.logo) if school_info else ""

    # Class Position Map
    aggregated = (
        Result.objects.filter(
            student_subject__student__class_arm=class_arm,
            result_sheet__academic_session=session,
            result_sheet__academic_term=term,
            result_sheet__published=True,
        )
        .values("student_subject__student")
        .annotate(
            total_score=Sum("score"),
            subject_count=Count("student_subject__class_subject__subject", distinct=True),
        )
    )
    ranks = []
    for item in aggregated:
        avg = item["total_score"] / item["subject_count"] if item["subject_count"] else 0
        ranks.append({"student_id": item["student_subject__student"], "average": float(avg)})
    ranks.sort(key=lambda x: x["average"], reverse=True)

    position_map = {}
    rank, previous = 0, None
    for index, item in enumerate(ranks):
        if item["average"] != previous:
            rank = index + 1
            previous = item["average"]
        position_map[item["student_id"]] = rank

    # Pre-fetch Student Results
    results_by_student = {}
    for res in (
        Result.objects.filter(
            student_subject__student__in=students,
            result_sheet__academic_session=session,
            result_sheet__academic_term=term,
            result_sheet__published=True,
        )
        .select_related("student_subject__class_subject__subject")
        .order_by("student_subject__class_subject__subject__name", "assessment__order")
    ):
        results_by_student.setdefault(res.student_subject.student_id, []).append(res)

    attendance_map = {}
    for row in (
        AttendanceRecord.objects.filter(
            student__in=students, academic_session=session, academic_term=term
        )
        .values("student_id", "status")
        .annotate(n=Count("id"))
    ):
        attendance_map.setdefault(row["student_id"], {})[row["status"]] = row["n"]

    domain_map = get_domain_ratings(students, session, term)

    comment_map = {
        c.student_id: c.comment
        for c in ClassTeacherComment.objects.filter(
            student__in=students, academic_session=session, academic_term=term
        )
    }

    students_data = []
    for student in students:
        subject_map = {}
        for res in results_by_student.get(student.id, []):
            subject = res.student_subject.class_subject.subject
            entry = subject_map.setdefault(
                subject.id, {"subject": subject, "scores": {}, "total": Decimal("0")}
            )
            entry["scores"][res.assessment_id] = res.score
            entry["total"] += res.score

        report_rows = []
        for data in subject_map.values():
            total = data["total"]
            percentage = (float(total) / max_total * 100) if max_total else 0
            grade, remark = grade_for(percentage)
            report_rows.append({
                "subject": data["subject"],
                "cells": [
                    {"assessment": a, "score": data["scores"].get(a.id, "-")}
                    for a in assessments
                ],
                "total": total,
                "average": round(percentage, 2),
                "grade": grade,
                "remark": remark,
            })

        overall_total = sum((row["total"] for row in report_rows), Decimal("0"))
        overall_average = (
            float(overall_total) / len(report_rows) if report_rows else 0.0
        )

        counts = attendance_map.get(student.id, {})
        domains = domain_map.get(student.id, {"affective": {}, "psychomotor": {}})
        photo = getattr(student, "passport", None) or getattr(student.user, "profile_picture", None)

        students_data.append({
            "student": student,
            "photo": image_data_uri(photo),
            "report_rows": report_rows,
            "subject_count": len(report_rows),
            "overall_total": overall_total,
            "overall_average": round(overall_average, 2),
            "student_position": position_map.get(student.id, "-"),
            "school_days": sum(counts.values()),
            "days_present": counts.get("present", 0),
            "days_absent": counts.get("absent", 0),
            "affective_ratings": domains["affective"],
            "psychomotor_ratings": domains["psychomotor"],
            "teacher_remark": comment_map.get(student.id, ""),
        })

    context = {
        "class_arm": class_arm,
        "session": session,
        "term": term,
        "class_population": class_population,
        "assessments": assessments,
        "max_total": max_total,
        "students_data": students_data,
        "school_info": school_info,
        "logo_uri": logo_uri,
    }

    html_string = render_to_string("reports/bulk_report_card_pdf.html", context)
    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html_string.encode("UTF-8")), result)

    if not pdf.err:
        response = HttpResponse(result.getvalue(), content_type="application/pdf")
        filename = f"Report_Cards_{class_arm.academic_class.name}_{class_arm.name}.pdf"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    return HttpResponse("Error generating PDF", status=500)


# =============================================================================
# ANNUAL REPORT CARD VIEW (3RD TERM)
# =============================================================================

class AnnualReportCardView(View):
    def get(self, request, student_id, session_id):
        student = get_object_or_404(Student, pk=student_id)
        session = get_object_or_404(AcademicSession, pk=session_id)

        # Access check
        is_admin = request.user.role in [User.Role.ADMIN, User.Role.SUPER_ADMIN]
        if not is_admin and student.user_id != request.user.id:
            raise PermissionDenied

        current_term = AcademicTerm.objects.filter(
            academic_session=session, is_current=True
        ).first()

        if current_term and "third" not in current_term.name.lower() and "3rd" not in current_term.name.lower():
            messages.warning(
                request, "Annual Report Cards are only available during the 3rd Term."
            )
            return redirect("students:dashboard")

        results = Result.objects.filter(
            student_subject__student=student,
            result_sheet__academic_session=session,
            result_sheet__published=True,
        ).select_related(
            "student_subject__class_subject__subject",
            "result_sheet__academic_term",
        )

        subject_map = {}
        for res in results:
            subject = res.student_subject.class_subject.subject
            term_name = res.result_sheet.academic_term.name.lower()

            if subject.id not in subject_map:
                subject_map[subject.id] = {
                    "subject": subject,
                    "first_term": Decimal("0.00"),
                    "second_term": Decimal("0.00"),
                    "third_term": Decimal("0.00"),
                    "has_first": False,
                    "has_second": False,
                    "has_third": False,
                }

            if "first" in term_name or "1st" in term_name:
                subject_map[subject.id]["first_term"] += res.score
                subject_map[subject.id]["has_first"] = True
            elif "second" in term_name or "2nd" in term_name:
                subject_map[subject.id]["second_term"] += res.score
                subject_map[subject.id]["has_second"] = True
            elif "third" in term_name or "3rd" in term_name:
                subject_map[subject.id]["third_term"] += res.score
                subject_map[subject.id]["has_third"] = True

        if not subject_map and hasattr(student, "class_arm") and student.class_arm:
            class_subjects = ClassSubject.objects.filter(
                academic_class=student.class_arm.academic_class
            ).select_related("subject")

            for cs in class_subjects:
                subject_map[cs.subject.id] = {
                    "subject": cs.subject,
                    "first_term": Decimal("0.00"),
                    "second_term": Decimal("0.00"),
                    "third_term": Decimal("0.00"),
                    "has_first": False,
                    "has_second": False,
                    "has_third": False,
                }

        subject_results = []
        for data in subject_map.values():
            total_score = data["first_term"] + data["second_term"] + data["third_term"]
            annual_avg = round(total_score / Decimal("3"), 2)

            subject_results.append({
                "subject": data["subject"],
                "first_term": data["first_term"] if data["has_first"] else Decimal("0.00"),
                "second_term": data["second_term"] if data["has_second"] else Decimal("0.00"),
                "third_term": data["third_term"] if data["has_third"] else Decimal("0.00"),
                "annual_average": annual_avg,
            })

        context = {
            "student": student,
            "session": session,
            "subject_results": subject_results,
        }
        return render(request, "reports/annual_report.html", context)


@login_required
@role_required([User.Role.TEACHER])
def class_teacher_students(request):
    teacher = get_object_or_404(Staff, user=request.user, active=True)
    class_teacher = ClassTeacher.objects.filter(teacher=teacher, active=True).first()
    
    students = []
    if class_teacher:
        students = Student.objects.filter(
            current_class_arm=class_teacher.class_arm,
            active=True
        ).select_related("user")

    context = {
        "class_teacher": class_teacher,
        "students": students,
    }
    return render(request, "staff/class_teacher_students1.html", context)



@login_required
@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def teacher_student_report(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related("user", "class_arm", "class_arm__academic_class"),
        pk=student_id,
    )
    
    # Verify class teacher ownership if the user is a regular teacher
    if request.user.role == User.Role.TEACHER:
        is_class_teacher = ClassTeacher.objects.filter(
            teacher__user=request.user,
            class_arm=student.class_arm,
            active=True
        ).exists()
        
        if not is_class_teacher:
            messages.error(request, "You are not authorized to view report sheets for students outside your assigned class arm.")
            return redirect("staff:teacher_dashboard")

    session_id = request.GET.get("session")
    term_id = request.GET.get("term")

    if session_id and session_id.isdigit():
        session = AcademicSession.objects.filter(pk=session_id).first()
    else:
        session = (
            AcademicSession.objects.filter(is_current=True).first()
            or AcademicSession.objects.filter(is_active=True).first()
            or AcademicSession.objects.last()
        )

    if term_id and term_id.isdigit():
        term = AcademicTerm.objects.filter(pk=term_id).first()
    else:
        term = (
            AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
            if session
            else None
        ) or (
            AcademicTerm.objects.filter(academic_session=session).first()
            if session
            else AcademicTerm.objects.first()
        )

    if not session or not term:
        messages.error(request, "No valid academic session or term found.")
        return redirect("staff:class_teacher_students")

    assessments = list(AssessmentType.objects.filter(active=True).order_by("order"))

    # Teachers can view results regardless of publication status for review purposes
    results = Result.objects.filter(
        student_subject__student=student,
        result_sheet__academic_session=session,
        result_sheet__academic_term=term,
    ).select_related(
        "student_subject__class_subject__subject",
        "assessment",
    ).order_by("student_subject__class_subject__subject__name", "assessment__order")

    subject_map = {}
    for res in results:
        subject = res.student_subject.class_subject.subject
        if subject.id not in subject_map:
            subject_map[subject.id] = {
                "subject": subject,
                "scores": {},
                "total": Decimal("0"),
            }
        subject_map[subject.id]["scores"][res.assessment_id] = res.score
        subject_map[subject.id]["total"] += res.score

    max_total = sum(getattr(asm, "score", 100) for asm in assessments) or 100

    report_rows = []
    for data in subject_map.values():
        cells = [
            {
                "assessment": assessment,
                "score": data["scores"].get(assessment.id, "-"),
            }
            for assessment in assessments
        ]

        total = data["total"]
        average = (float(total) / max_total * 100) if max_total else 0
        grade, remark = grade_for(average)

        report_rows.append({
            "subject": data["subject"],
            "cells": cells,
            "total": total,
            "average": round(average, 2),
            "grade": grade,
            "remark": remark,
        })

    overall_total = sum(row["total"] for row in report_rows)
    overall_average = (float(overall_total) / len(report_rows)) if report_rows else 0

    # Class Position Calculation (incorporating published or all results depending on preference)
    class_students = Student.objects.filter(class_arm=student.class_arm, active=True)
    class_population = class_students.count()

    aggregated_averages = (
        Result.objects.filter(
            student_subject__student__class_arm=student.class_arm,
            result_sheet__academic_session=session,
            result_sheet__academic_term=term,
        )
        .values("student_subject__student")
        .annotate(
            total_score=Sum("score"),
            subject_count=Count("student_subject__class_subject__subject", distinct=True),
        )
    )

    student_ranks = []
    for item in aggregated_averages:
        avg = item["total_score"] / item["subject_count"] if item["subject_count"] else 0
        student_ranks.append({
            "student_id": item["student_subject__student"],
            "average": float(avg),
        })

    student_ranks.sort(key=lambda x: x["average"], reverse=True)

    student_position = None
    rank = 0
    previous_average = None
    for index, item in enumerate(student_ranks):
        if item["average"] != previous_average:
            rank = index + 1
            previous_average = item["average"]
        if item["student_id"] == student.id:
            student_position = rank
            break

    # Attendance Data
    attendance_records = AttendanceRecord.objects.filter(
        student=student,
        academic_session=session,
        academic_term=term,
    )
    days_present = attendance_records.filter(status="present").count()
    days_absent = attendance_records.filter(status="absent").count()
    times_late = attendance_records.filter(status="late").count()
    school_days = attendance_records.count()

    # Domains Rating Resolution
    domain_data = get_domain_ratings([student], session, term).get(
        student.id, {"affective": {}, "psychomotor": {}}
    )

    # Class Teacher Comment
    comment_obj = ClassTeacherComment.objects.filter(
        student=student, academic_session=session, academic_term=term
    ).first()
    teacher_remark = comment_obj.comment if comment_obj else ""

    context = {
        "student": student,
        "session": session,
        "term": term,
        "all_sessions": AcademicSession.objects.all(),
        "all_terms": AcademicTerm.objects.all(),
        "assessments": assessments,
        "report_rows": report_rows,
        "overall_total": overall_total,
        "overall_average": round(overall_average, 2),
        "student_position": student_position or "N/A",
        "class_population": class_population,
        "school_days": school_days,
        "days_present": days_present,
        "days_absent": days_absent,
        "times_late": times_late,
        "affective_ratings": domain_data["affective"],
        "psychomotor_ratings": domain_data["psychomotor"],
        "rating_scale": RATING_SCALE,
        "teacher_remark": teacher_remark,
    }

    return render(request, "reports/teacher_student_report.html", context)