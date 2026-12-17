from decimal import Decimal
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import AcademicSession, AcademicTerm, ClassArm
from apps.finance.models import Invoice
from apps.finance.models import ResultAccessControl
from apps.staff.models import ClassTeacher, Staff
from apps.students.models import Student

from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce



def _get_current_session():
    return (
        AcademicSession.objects.filter(is_current=True).first()
        or AcademicSession.objects.order_by("-id").first()
    )


def _get_current_term(session):
    if not session:
        return None
    try:
        return (
            AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
            or AcademicTerm.objects.filter(academic_session=session).order_by("id").first()
        )
    except Exception:
        return AcademicTerm.objects.filter(academic_session=session).order_by("id").first()


def _student_name(student):
    full = f"{student.user.first_name} {student.user.last_name}".strip()
    return full or student.user.username








from django.db.models import Sum


def _invoice_totals(invoices):
    billed_by_student = {}
    paid_by_student = {}

    for inv in invoices:
        sid = inv.student_id
        billed_by_student.setdefault(sid, Decimal("0.00"))
        paid_by_student.setdefault(sid, Decimal("0.00"))

        # Billed amount
        if hasattr(inv, "total_amount") and inv.total_amount is not None:
            billed = Decimal(str(inv.total_amount))
        elif hasattr(inv, "amount") and inv.amount is not None:
            billed = Decimal(str(inv.amount))
        elif hasattr(inv, "items"):
            billed = sum(
                (Decimal(str(getattr(item, "amount", 0) or 0)) * Decimal(str(getattr(item, "quantity", 1) or 1)))
                for item in inv.items.all()
            )
        else:
            billed = Decimal("0.00")

        # Paid amount
        if hasattr(inv, "amount_paid") and inv.amount_paid is not None:
            paid = Decimal(str(inv.amount_paid))
        elif hasattr(inv, "paid_amount") and inv.paid_amount is not None:
            paid = Decimal(str(inv.paid_amount))
        elif hasattr(inv, "payments"):
            paid = sum(
                (Decimal(str(getattr(p, "amount", 0) or 0)) for p in inv.payments.all()),
                Decimal("0.00"),
            )
        else:
            paid = Decimal("0.00")

        billed_by_student[sid] += billed
        paid_by_student[sid] += paid

    return billed_by_student, paid_by_student


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER]),
    name="dispatch",
)
class ReportsMetadataAPIView(View):
    """
    GET /api/reports/
    Returns active session/term, summary counts, class arms with student lists,
    finance figures, and report access status.
    """

    def get(self, request):
        user = request.user
        is_admin = user.role in (User.Role.ADMIN, User.Role.SUPER_ADMIN)
        # Keep fee figures restricted to Admin/Super Admin (never teachers or VPs)
        show_finance = is_admin

        session_id = request.GET.get("session")
        term_id = request.GET.get("term")

        sessions = list(AcademicSession.objects.order_by("-id"))
        current_session = (
            get_object_or_404(AcademicSession, pk=session_id)
            if session_id
            else _get_current_session()
        )

        terms = list(
            AcademicTerm.objects.filter(academic_session=current_session).order_by("id")
            if current_session
            else []
        )
        current_term = (
            get_object_or_404(AcademicTerm, pk=term_id, academic_session=current_session)
            if (term_id and current_session)
            else _get_current_term(current_session)
        )

        if is_admin:
            class_arms = list(
                ClassArm.objects.select_related("academic_class")
                .order_by("academic_class__name", "name", "id")
            )
        else:
            staff = Staff.objects.filter(user=user, active=True).first()
            arm_ids = (
                list(
                    ClassTeacher.objects.filter(teacher=staff, active=True).values_list(
                        "class_arm_id", flat=True
                    )
                )
                if staff
                else []
            )
            class_arms = list(
                ClassArm.objects.filter(id__in=arm_ids)
                .select_related("academic_class")
                .order_by("academic_class__name", "name", "id")
            )

        students = list(
            Student.objects.filter(active=True, class_arm__in=class_arms)
            .select_related("user", "class_arm__academic_class")
            .order_by("registration_number", "user__first_name", "id")
        )
        student_ids = [s.id for s in students]

        # Access control map (defaults to allowed until wired to your access model)
                # Access control map (OneToOne per student; blocked=True means restricted)
        access_map = {
            rac.student_id: rac
            for rac in ResultAccessControl.objects.filter(student_id__in=student_ids)
        }


        # Finance summary & per-student fee map
        finance_map = {}
        summary = {
            "total_students": len(students),
            "fully_paid": 0,
            "partial_payment": 0,
            "unpaid": 0,
        }

        if show_finance and student_ids:
            zero = Value(Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2))
            invoices_qs = (
                Invoice.objects.filter(student_id__in=student_ids)
                .select_related("fee_structure")
                .annotate(
                    billed_total=Coalesce(Sum("items__amount", distinct=True), zero),
                    paid_total=Coalesce(Sum("payments__amount", distinct=True), zero),
                )
            )
            if current_session:
                invoices_qs = invoices_qs.filter(fee_structure__academic_session=current_session)
            if current_term:
                invoices_qs = invoices_qs.filter(fee_structure__academic_term=current_term)

            billed_by_student = {sid: Decimal("0.00") for sid in student_ids}
            paid_by_student = {sid: Decimal("0.00") for sid in student_ids}

            for inv in invoices_qs:
                billed_by_student[inv.student_id] += Decimal(str(inv.billed_total or 0))
                paid_by_student[inv.student_id] += Decimal(str(inv.paid_total or 0))

            for st in students:
                billed = billed_by_student.get(st.id, Decimal("0.00"))
                paid = paid_by_student.get(st.id, Decimal("0.00"))
                balance = max(Decimal("0.00"), billed - paid)

                if billed <= Decimal("0.00") or paid >= billed:
                    status = "Paid"
                    summary["fully_paid"] += 1
                elif paid > Decimal("0.00"):
                    status = "Partial"
                    summary["partial_payment"] += 1
                else:
                    status = "Unpaid"
                    summary["unpaid"] += 1

                finance_map[st.id] = {
                    "billed": f"{billed:.2f}",
                    "paid": f"{paid:.2f}",
                    "balance": f"{balance:.2f}",
                    "status": status,
                }




        students_by_arm = {arm.id: [] for arm in class_arms}
        for st in students:
            rac = access_map.get(st.id)
            is_blocked = bool(rac and rac.blocked)
            fin = finance_map.get(st.id)
            students_by_arm.setdefault(st.class_arm_id, []).append(
                {
                    "id": st.id,
                    "name": _student_name(st),
                    "registration_number": getattr(st, "registration_number", "") or "",
                    "class_arm_id": st.class_arm_id,
                    "access_allowed": not is_blocked,
                    "access_reason": (
                        rac.reason if (rac and rac.reason) else "Outstanding school fees."
                    ),
                    "finance": fin,
                }
            )


        return JsonResponse(
            {
                "active_session": (
                    {"id": current_session.id, "name": current_session.name}
                    if current_session
                    else None
                ),
                "active_term": (
                    {"id": current_term.id, "name": current_term.name}
                    if current_term
                    else None
                ),
                "sessions": [{"id": s.id, "name": s.name} for s in sessions],
                "terms": [{"id": t.id, "name": t.name} for t in terms],
                "show_finance": show_finance,
                "summary": summary,
                "class_arms": [
                    {
                        "id": arm.id,
                        "label": f"{arm.academic_class.name} {arm.name}".strip(),
                        "students": students_by_arm.get(arm.id, []),
                    }
                    for arm in class_arms
                ],
            }
        )
