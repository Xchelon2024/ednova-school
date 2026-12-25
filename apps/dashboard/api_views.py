from decimal import Decimal

from django.db.models import Case, CharField, Count, Q, Sum, Value, When
from django.db.models.functions import TruncMonth
from django.http import JsonResponse
from django.utils import timezone
from django.views import View

from apps.academics.models import (
    AcademicClass,
    AcademicSession,
    AcademicTerm,
    ClassArm,
)
from apps.accounts.models import User
from apps.attendance.models import AttendanceRecord
from apps.finance.models import Invoice, InvoiceItem, Payment
from apps.results.grading import GRADE_SCALE
from apps.results.models import Result, ResultSheet
from apps.staff.models import Staff
from apps.students.access import visible_students
from apps.students.models import Student


def _student_display_name(student):
    user = getattr(student, "user", None)
    if not user:
        return f"Student #{student.id}"
    full = f"{user.first_name} {user.last_name}".strip()
    return full or user.username


class DashboardOverviewAPIView(View):
    def get(self, request):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Unauthorized"}, status=401)

        role = request.user.role
        is_leader = role in (User.Role.ADMIN, User.Role.SUPER_ADMIN)
        is_money = role in (User.Role.ADMIN, User.Role.SUPER_ADMIN)
        is_teaching = role in (User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER)

        current_session = AcademicSession.objects.filter(is_current=True).first()
        current_term = (
            AcademicTerm.objects.filter(
                academic_session=current_session, is_current=True
            ).first()
            if current_session
            else None
        )

        mine = visible_students(request.user)  # teachers: own class only
        total_students = mine.filter(active=True).count()
        session_students = (
            mine.filter(active=True, academic_session=current_session).count()
            if current_session
            else 0
        )
        total_staff = Staff.objects.filter(active=True).count()

        class_arm_population = (
            list(
                mine.filter(active=True, academic_session=current_session)
                .values("class_arm__id", "class_arm__name", "academic_class__name")
                .annotate(student_count=Count("id"))
                .order_by("academic_class__name", "class_arm__name")
            )
            if current_session
            else []
        )

        students_by_class = [
            {
                "label": f'{row["academic_class__name"] or ""} {row["class_arm__name"] or ""}'.strip(),
                "value": row["student_count"],
            }
            for row in class_arm_population
        ]

        fees_payload = None
        payments_payload = []
        revenue_trend = []
        if is_money and current_session and current_term:
            invoice_ids = list(
                Invoice.objects.filter(
                    fee_structure__academic_session=current_session,
                    fee_structure__academic_term=current_term,
                ).values_list("id", flat=True)
            )
            expected = Decimal("0.00")
            collected = Decimal("0.00")
            if invoice_ids:
                expected = (
                    InvoiceItem.objects.filter(invoice_id__in=invoice_ids).aggregate(
                        total=Sum("amount")
                    )["total"]
                    or Decimal("0.00")
                )
                collected = (
                    Payment.objects.filter(invoice_id__in=invoice_ids).aggregate(
                        total=Sum("amount")
                    )["total"]
                    or Decimal("0.00")
                )

            fees_payload = {
                "expected": float(expected),
                "collected": float(collected),
                "outstanding": float(max(Decimal("0.00"), expected - collected)),
            }

            recent_payments = (
                Payment.objects.filter(
                    invoice__fee_structure__academic_session=current_session,
                    invoice__fee_structure__academic_term=current_term,
                )
                .select_related(
                    "invoice",
                    "invoice__student__user",
                    "invoice__student__class_arm__academic_class",
                    "receipt",
                )
                .order_by("-payment_date", "-id")[:5]
            )
            for p in recent_payments:
                st = p.invoice.student
                arm = getattr(st, "class_arm", None)
                cls_label = (
                    f"{arm.academic_class.name} {arm.name}".strip()
                    if arm and arm.academic_class
                    else _student_display_name(st)
                )
                receipt_no = (
                    p.receipt.receipt_number
                    if getattr(p, "receipt", None)
                    else f"#{p.id}"
                )
                payments_payload.append(
                    {
                        "receipt": receipt_no,
                        "cls": cls_label,
                        "when": p.payment_date.strftime("%d %b") if p.payment_date else "",
                        "amount": float(p.amount or 0),
                    }
                )

            monthly = (
                Payment.objects.filter(invoice__fee_structure__academic_session=current_session)
                .annotate(month=TruncMonth("payment_date"))
                .values("month")
                .annotate(total_amount=Sum("amount"))
                .order_by("month")
            )
            revenue_trend = [
                {
                    "label": m["month"].strftime("%b %Y") if m["month"] else "",
                    "value": float(m["total_amount"] or 0),
                }
                for m in monthly
            ]

        results_progress = []
        grade_distribution = []
        if is_teaching and current_session and current_term:
            sheets = ResultSheet.objects.filter(
                academic_session=current_session,
                academic_term=current_term,
            ).select_related("teacher_subject__class_arm__academic_class")

            by_arm = {}
            for s in sheets:
                ts = getattr(s, "teacher_subject", None)
                arm = getattr(ts, "class_arm", None)
                label = (
                    f"{arm.academic_class.name} {arm.name}".strip()
                    if arm and arm.academic_class
                    else "Class"
                )
                bucket = by_arm.setdefault(label, {"total": 0, "published": 0})
                bucket["total"] += 1
                if s.published:
                    bucket["published"] += 1

            results_progress = [
                {
                    "label": label,
                    "value": round((v["published"] / v["total"]) * 100) if v["total"] else 0,
                }
                for label, v in list(by_arm.items())[:8]
            ]

            when_conditions = [
                When(score__gte=min_score, then=Value(grade))
                for min_score, grade, _ in GRADE_SCALE
            ]
            grade_counts = (
                Result.objects.filter(
                    result_sheet__academic_session=current_session,
                    result_sheet__academic_term=current_term,
                    result_sheet__published=True,
                )
                .annotate(
                    grade=Case(
                        *when_conditions, default=Value("F9"), output_field=CharField()
                    )
                )
                .values("grade")
                .annotate(total=Count("id"))
            )
            grade_map = {row["grade"]: row["total"] for row in grade_counts}
            grade_distribution = [
                {"label": grade, "value": grade_map.get(grade, 0)}
                for _, grade, _ in GRADE_SCALE
            ]

        today = timezone.localdate()
        att_stats = (
            AttendanceRecord.objects.filter(
                academic_session=current_session,
                academic_term=current_term,
                date=today,
                student__in=mine,
            ).aggregate(
                present=Count("id", filter=Q(status="present")),
                late=Count("id", filter=Q(status="late")),
                total=Count("id"),
            )
            if current_session and current_term
            else {"present": 0, "late": 0, "total": 0}
        )
        att_total = att_stats["total"] or 0
        att_present_or_late = (att_stats["present"] or 0) + (att_stats["late"] or 0)

        return JsonResponse(
            {
                "session": current_session.name if current_session else None,
                "term": current_term.name if current_term else None,
                "counts": {
                    "total_students": total_students,
                    "session_students": session_students,
                    "total_staff": total_staff,
                    "total_classes": AcademicClass.objects.count(),
                    "total_class_arms": ClassArm.objects.count(),
                },
                "staff": {"total": total_staff, "present": total_staff} if is_leader else None,
                "studentsByClass": students_by_class,
                "fees": fees_payload,
                "payments": payments_payload,
                "revenueTrend": revenue_trend,
                "resultsProgress": results_progress,
                "gradeDistribution": grade_distribution,
                "attendanceToday": {
                    "total": att_total,
                    "present_or_late": att_present_or_late,
                    "rate": round((att_present_or_late / att_total) * 100, 1) if att_total else None,
                },
            }
        )
