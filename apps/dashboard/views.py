from django.shortcuts import render
from django.db.models import Count, Sum

from django.utils import timezone
from apps.attendance.models import AttendanceRecord

from apps.students.models import Student
from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    AcademicClass,
    ClassArm,
)

from django.db.models import Case, CharField, Count, Sum, Value, When
from django.db.models.functions import TruncMonth
from apps.staff.models import Staff
from apps.finance.models import Invoice
from apps.finance.models import Invoice, Payment
from apps.results.models import ResultSheet, Result
import json
from apps.staff.models import Staff, TeacherSubject, ClassTeacher

import json

from django.db.models import Q

import json
from collections import Counter
from django.db.models import Case, Value, When, CharField, Count
from django.shortcuts import render

# Import GRADE_SCALE directly from your existing grading module
from apps.results.grading import GRADE_SCALE
from apps.results.models import Result



def dashboard(request):
    # -----------------------------
    # CURRENT ACADEMIC SESSION & TERM
    # -----------------------------
    current_session = AcademicSession.objects.filter(is_current=True).first()
    current_term = (
        AcademicTerm.objects.filter(academic_session=current_session, is_current=True).first()
        if current_session else None
    )

    # -----------------------------
    # CORE METRICS
    # -----------------------------
    session_students = (
        Student.objects.filter(active=True, academic_session=current_session).count()
        if current_session else 0
    )
    total_students = Student.objects.filter(active=True).count()
    total_staff = Staff.objects.filter(active=True).count()
    total_classes = AcademicClass.objects.count()
    total_class_arms = ClassArm.objects.count()

    # -----------------------------
    # CLASS POPULATIONS & CHARTS
    # -----------------------------
    class_population = (
        Student.objects.filter(active=True, academic_session=current_session)
        .values("academic_class__id", "academic_class__name")
        .annotate(student_count=Count("id"))
        .order_by("academic_class__name")
        if current_session else []
    )

    class_arm_population = (
        Student.objects.filter(active=True, academic_session=current_session)
        .values("class_arm__id", "class_arm__name", "academic_class__name")
        .annotate(student_count=Count("id"))
        .order_by("academic_class__name", "class_arm__name")
        if current_session else []
    )

    class_chart_labels = [item["academic_class__name"] for item in class_population]
    class_chart_data = [item["student_count"] for item in class_population]

    class_arm_chart_labels = [
        f'{item["academic_class__name"]} {item["class_arm__name"]}'
        for item in class_arm_population
    ]
    class_arm_chart_data = [item["student_count"] for item in class_arm_population]

    # -----------------------------
    # FINANCIAL ANALYTICS (Optimized ORM Queries)
    # -----------------------------
    finance_invoices = (
        Invoice.objects.filter(
            fee_structure__academic_session=current_session,
            fee_structure__academic_term=current_term,
        )
        if current_session and current_term else Invoice.objects.none()
    )

    # Calculate financial totals via Database Aggregation (Fast)
    financial_summary = finance_invoices.aggregate(
        total_invoiced=Sum("items__amount"),
        total_collected=Sum("payments__amount"),
        paid_count=Count("id", filter=Q(status="paid")),
        partial_count=Count("id", filter=Q(status="partial")),
        unpaid_count=Count("id", filter=Q(status="unpaid")),
    )

    total_invoiced = financial_summary["total_invoiced"] or 0
    total_collected = financial_summary["total_collected"] or 0
    total_outstanding = total_invoiced - total_collected
    collection_rate = (total_collected / total_invoiced * 10) if total_invoiced > 0 else 0

    recent_payments = (
        Payment.objects.filter(
            invoice__fee_structure__academic_session=current_session,
            invoice__fee_structure__academic_term=current_term,
        )
        .select_related("invoice", "invoice__student", "invoice__student__user")
        .order_by("-payment_date", "-id")[:5]
        if current_session and current_term else []
    )

    # -----------------------------
    # 1. GRADE DISTRIBUTION ANALYTICS
    # -----------------------------
    # Aggregates letter grades across published result sheets
    

# -------------------------------------------------------------
    # 1. DYNAMIC GRADE DISTRIBUTION USING YOUR GRADE_SCALE
    # -------------------------------------------------------------
    # Build Django 'When' conditions dynamically from GRADE_SCALE
    # GRADE_SCALE is sorted highest-to-lowest: [(80, 'A1', ...), (75, 'B2', ...), ...]
    when_conditions = [
        When(score__gte=min_score, then=Value(grade))
        for min_score, grade, _ in GRADE_SCALE
    ]

    # Run database aggregation using the imported scale
    grade_counts = (
        Result.objects.filter(
            result_sheet__academic_session=current_session,
            result_sheet__academic_term=current_term,
            result_sheet__published=True
        )
        .annotate(
            grade=Case(
                *when_conditions,
                default=Value("F9"),
                output_field=CharField()
            )
        )
        .values("grade")
        .annotate(total=Count("id"))
        if current_session and current_term else []
    )

    # Maintain the exact order defined in GRADE_SCALE for chart labels
    grade_categories = [grade for _, grade, _ in GRADE_SCALE]
    
    # Map queryset result count to grade categories
    grade_data_map = {item["grade"]: item["total"] for item in grade_counts}
    
    grade_chart_labels = grade_categories
    grade_chart_data = [grade_data_map.get(g, 0) for g in grade_categories]
    # -----------------------------
    # 2. MONTHLY FEE COLLECTION TREND
    # -----------------------------
    # Groups payments by month for the current session
    monthly_payments = (
        Payment.objects.filter(
            invoice__fee_structure__academic_session=current_session
        )
        .annotate(month=TruncMonth("payment_date"))
        .values("month")
        .annotate(total_amount=Sum("amount"))
        .order_by("month")
        if current_session else []
    )

    revenue_trend_labels = [
        item["month"].strftime("%b %Y") if item["month"] else "" 
        for item in monthly_payments
    ]
    revenue_trend_data = [float(item["total_amount"] or 0) for item in monthly_payments]

    # -----------------------------
    # 3. GENDER DEMOGRAPHICS
    # -----------------------------
    gender_counts = (
        Student.objects.filter(active=True, academic_session=current_session)
        .values("gender")
        .annotate(total=Count("id"))
        if current_session else []
    )

    gender_map = {item["gender"]: item["total"] for item in gender_counts}
    gender_chart_labels = ["Male", "Female"]
    gender_chart_data = [gender_map.get("M", 0), gender_map.get("F", 0)]

    # -----------------------------
    # ATTENDANCE ANALYTICS
    # -----------------------------
    today = timezone.localdate()
    attendance_today = (
        AttendanceRecord.objects.filter(
            academic_session=current_session,
            academic_term=current_term,
            date=today,
        )
        if current_session and current_term else AttendanceRecord.objects.none()
    )

    attendance_stats = attendance_today.aggregate(
        present=Count("id", filter=Q(status="present")),
        absent=Count("id", filter=Q(status="absent")),
        late=Count("id", filter=Q(status="late")),
        excused=Count("id", filter=Q(status="excused")),
        total=Count("id"),
    )

    attendance_present = attendance_stats["present"]
    attendance_absent = attendance_stats["absent"]
    attendance_late = attendance_stats["late"]
    attendance_excused = attendance_stats["excused"]
    attendance_total = attendance_stats["total"]
    attendance_rate = (
        ((attendance_present + attendance_late) / attendance_total * 100)
        if attendance_total > 0 else 0
    )




    # -----------------------------
    # RESULTS OVERVIEW
    # -----------------------------
    result_sheets = (
        ResultSheet.objects.filter(
            academic_session=current_session,
            academic_term=current_term,
        )
        if current_session and current_term else ResultSheet.objects.none()
    )

    total_result_sheets = result_sheets.count()
    published_result_sheets = result_sheets.filter(published=True).count()
    pending_result_sheets = result_sheets.filter(published=False).count()
    total_results = Result.objects.filter(result_sheet__in=result_sheets).count()
    published_percentage = (
        (published_result_sheets / total_result_sheets * 100)
        if total_result_sheets > 0 else 0
    )

    # -----------------------------
    # CONTEXT CONSTRUCTION
    # -----------------------------
    context = {
        "current_session": current_session,
        "current_term": current_term,
        "total_students": total_students,
        "session_students": session_students,
        "total_staff": total_staff,
        "total_classes": total_classes,
        "total_class_arms": total_class_arms,
        "class_population": class_population,
        "total_invoiced": total_invoiced,
        "total_collected": total_collected,
        "total_outstanding": total_outstanding,
        "collection_rate": collection_rate,
        "paid_invoices": financial_summary["paid_count"],
        "partial_invoices": financial_summary["partial_count"],
        "unpaid_invoices": financial_summary["unpaid_count"],
        "recent_payments": recent_payments,
        "class_chart_labels": json.dumps(class_chart_labels),
        "class_chart_data": json.dumps(class_chart_data),
        "class_arm_chart_labels": json.dumps(class_arm_chart_labels),
        "class_arm_chart_data": json.dumps(class_arm_chart_data),
        "attendance_present": attendance_present,
        "attendance_absent": attendance_absent,
        "attendance_late": attendance_late,
        "attendance_excused": attendance_excused,
        "attendance_total": attendance_total,
        "attendance_rate": attendance_rate,
        "total_result_sheets": total_result_sheets,
        "published_result_sheets": published_result_sheets,
        "pending_result_sheets": pending_result_sheets,
        "total_results": total_results,
        "published_percentage": published_percentage,
        "grade_chart_labels": json.dumps(grade_chart_labels),
        "grade_chart_data": json.dumps(grade_chart_data),
        "revenue_trend_labels": json.dumps(revenue_trend_labels),
        "revenue_trend_data": json.dumps(revenue_trend_data),
        "gender_chart_labels": json.dumps(gender_chart_labels),
        "gender_chart_data": json.dumps(gender_chart_data),

    }

    return render(request, "dashboard/index.html", context)


def teacher_dashboard(request):

    staff = Staff.objects.filter(
        user=request.user,
        active=True,
    ).first()

    current_session = AcademicSession.objects.filter(
        is_current=True
    ).first()

    current_term = (
        AcademicTerm.objects.filter(
            academic_session=current_session,
            is_current=True,
        ).first()
        if current_session
        else None
    )

    class_teacher = (
        ClassTeacher.objects.filter(
            teacher=staff,
            active=True,
        ).first()
        if staff
        else None
    )

    context = {
        "staff": staff,
        "current_session": current_session,
        "current_term": current_term,
        "class_teacher": class_teacher,
    }

    return render(
        request,
        "dashboard/teacher.html",
        context,
    )







