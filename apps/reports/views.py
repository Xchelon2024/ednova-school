import base64
import mimetypes
from collections import defaultdict
from decimal import Decimal
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views import View
from django.views.decorators.http import require_POST

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    ClassArm,
    ClassSubject,
)
from apps.finance.models import ResultAccessControl
from apps.finance.services import can_access_results
from apps.promotions.utils import evaluate_student_annual_promotion
from apps.results.grading import calculate_grade
from apps.results.models import AssessmentType, Result
from apps.staff.models import ClassTeacher, Staff
from apps.students.models import Student
from core.models import School

from .ranking import term_slot
from .services import (
    build_class_cards,
    build_report_card,
    fee_totals,
    resolve_session_term,
)

ADMINS = (User.Role.ADMIN, User.Role.SUPER_ADMIN)
STAFF_VIEWERS = ADMINS + (User.Role.VICE_PRINCIPAL,)   # may view any card
FEE_VIEWERS = ADMINS                                   # may see fee figures


# -----------------------------------------------------------------------------
# HELPERS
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
    """Kept for old imports. Now uses the WAEC scale from apps.results.grading."""
    g = calculate_grade(percentage, 100)
    return g["grade"], g["remark"]


def _is_class_teacher(user, class_arm_id):
    return ClassTeacher.objects.filter(
        teacher__user=user, class_arm_id=class_arm_id, active=True
    ).exists()


def _student_access(user, student):
    """
    Returns True for 'staff view' (admin, VP, the student's own class teacher)
    and False for the student looking at their own card.
    Raises PermissionDenied for everyone else.
    """
    if user.role in STAFF_VIEWERS:
        return True
    if user.role == User.Role.TEACHER:
        if student.class_arm_id and _is_class_teacher(user, student.class_arm_id):
            return True
        raise PermissionDenied
    if student.user_id == user.id:
        return False
    raise PermissionDenied


# -----------------------------------------------------------------------------
# DASHBOARD AND RESULT ACCESS CONTROL
# -----------------------------------------------------------------------------

@role_required([*STAFF_VIEWERS, User.Role.TEACHER])
def report_card_dashboard(request):
    session, term = resolve_session_term(request.GET.get("session"), request.GET.get("term"))
    if not session or not term:
        messages.error(request, "No active academic term has been set.")
        return redirect("dashboard")

    role = request.user.role
    show_fees = role in FEE_VIEWERS

    arms = ClassArm.objects.select_related("academic_class").order_by(
        "academic_class__name", "name"
    )
    if role == User.Role.TEACHER:  # a teacher only sees the class they look after
        arms = arms.filter(
            pk__in=ClassTeacher.objects.filter(
                teacher__user=request.user, active=True
            ).values("class_arm_id")
        )
    arm_id = request.GET.get("arm")
    if arm_id and arm_id.isdigit():
        arms = arms.filter(pk=arm_id)
    arms = list(arms)

    # One query for all students, one for all invoices (not one per student).
    students = list(
        Student.objects.filter(class_arm__in=arms, active=True)
        .select_related("user", "class_arm", "class_arm__academic_class", "result_access_control")
        .order_by("registration_number")
    )
    totals = fee_totals([s.id for s in students], session, term) if show_fees else {}

    rows_by_arm = defaultdict(list)
    fully_paid = partial = unpaid = 0
    for student in students:
        control = getattr(student, "result_access_control", None)
        row = {
            "student": student,
            "access_blocked": control.blocked if control else False,
            "access_reason": control.reason if control else "",
            "total_billed": "", "total_paid": "", "balance": "",
            "financial_status": "", "financial_class": "",
        }
        if show_fees:
            t = totals.get(student.id, {"billed": Decimal("0"), "paid": Decimal("0")})
            billed, paid = t["billed"], t["paid"]
            row.update(total_billed=billed, total_paid=paid, balance=billed - paid)
            if billed <= 0 or paid <= 0:
                row.update(financial_status="Unpaid", financial_class="danger")
                unpaid += 1
            elif paid >= billed:
                row.update(financial_status="Fully Paid", financial_class="success")
                fully_paid += 1
            else:
                row.update(financial_status="Partial", financial_class="warning")
                partial += 1
        rows_by_arm[student.class_arm_id].append(row)

    class_data = [
        {
            "class_arm": arm,
            "students": rows_by_arm.get(arm.id, []),
            "student_count": len(rows_by_arm.get(arm.id, [])),
        }
        for arm in arms
    ]

    return render(request, "reports/report_card_dashboard.html", {
        "session": session,
        "term": term,
        "class_data": class_data,
        "total_students": len(students),
        "fully_paid": fully_paid,
        "partial": partial,
        "unpaid": unpaid,
        "show_fees": show_fees,
    })


@role_required(list(ADMINS))
@require_POST
def toggle_result_access(request, student_id):
    student = get_object_or_404(Student.objects.select_related("user"), pk=student_id)
    control, _ = ResultAccessControl.objects.get_or_create(student=student)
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
    else:
        messages.error(request, "Unknown action.")
    return redirect("reports:report_card_dashboard")


@role_required(list(ADMINS))
@require_POST
def bulk_toggle_result_access(request, class_arm_id):
    class_arm = get_object_or_404(
        ClassArm.objects.select_related("academic_class"), pk=class_arm_id
    )
    action = request.POST.get("action")  # "block" or "allow"
    scope = request.POST.get("scope", "all")  # "all", "owing", or "selected"
    reason = request.POST.get("reason", "").strip() or "Outstanding school fees."
    back = f"{reverse('reports:report_card_dashboard')}?arm={class_arm.id}"

    if action not in ("block", "allow"):
        messages.error(request, "Unknown action.")
        return redirect(back)

    students_qs = Student.objects.filter(class_arm=class_arm, active=True)

    if scope == "selected":
        selected_ids = [int(s) for s in request.POST.getlist("student_ids") if s.isdigit()]
        if not selected_ids:
            messages.warning(request, "No students were selected.")
            return redirect(back)
        students_qs = students_qs.filter(pk__in=selected_ids)
    elif scope == "owing":
        session, term = resolve_session_term()
        ids = list(students_qs.values_list("id", flat=True))
        totals = fee_totals(ids, session, term)
        owing = [
            sid for sid in ids
            if totals[sid]["billed"] <= 0 or totals[sid]["paid"] < totals[sid]["billed"]
        ]
        students_qs = students_qs.filter(pk__in=owing)

    target_students = list(students_qs)
    if not target_students:
        messages.info(
            request,
            f"No matching students found in {class_arm.academic_class.name} {class_arm.name}.",
        )
        return redirect(back)

    with transaction.atomic():
        for student in target_students:
            control, _ = ResultAccessControl.objects.get_or_create(student=student)
            control.blocked = action == "block"
            control.reason = reason if action == "block" else ""
            control.save()

    verb = "restricted" if action == "block" else "restored"
    messages.success(
        request,
        f"Result access {verb} for {len(target_students)} student(s) in "
        f"{class_arm.academic_class.name} {class_arm.name}.",
    )
    return redirect(back)


# -----------------------------------------------------------------------------
# INDIVIDUAL REPORT CARD (student, admin, VP and class teacher all share this)
# -----------------------------------------------------------------------------

def _card_context(request, student, staff_view):
    session, term = resolve_session_term(request.GET.get("session"), request.GET.get("term"))
    if not session or not term:
        return None
    # Students only ever see published results. Staff see drafts as a preview.
    card, shared = build_report_card(student, session, term, published_only=not staff_view)
    ctx = {
        "student": student,
        "session": session,
        "term": term,
        "all_sessions": AcademicSession.objects.all(),
        "all_terms": AcademicTerm.objects.all(),
        "assessments": shared["assessments"],
        "max_total": shared["max_total"],
        "class_population": shared["class_population"],
        "provisional": shared["provisional"],
        "preview": staff_view,
    }
    ctx.update(card or {"report_rows": [], "student_position": "-", "position_label": "-"})
    return ctx


@login_required
def student_report(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related("user", "class_arm", "class_arm__academic_class"),
        pk=student_id,
    )
    staff_view = _student_access(request.user, student)

    # The fee block applies to the student's own view only.
    if not staff_view and not can_access_results(student):
        messages.warning(
            request,
            "Your result access has been restricted. Please contact the school accounts office.",
        )
        return redirect("students:dashboard")

    if not student.class_arm_id:
        messages.error(request, "This student has not been placed in a class yet.")
        return redirect("reports:report_card_dashboard")

    ctx = _card_context(request, student, staff_view)
    if ctx is None:
        messages.error(request, "No valid academic session or term found.")
        return redirect("reports:report_card_dashboard")
    return render(request, "students/report_card.html", ctx)


@login_required
@role_required([User.Role.TEACHER, *STAFF_VIEWERS])
def teacher_student_report(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related("user", "class_arm", "class_arm__academic_class"),
        pk=student_id,
    )
    try:
        _student_access(request.user, student)
    except PermissionDenied:
        messages.error(
            request,
            "You are not authorized to view report sheets for students outside your assigned class arm.",
        )
        return redirect("staff:teacher_dashboard")

    if not student.class_arm_id:
        messages.error(request, "This student has not been placed in a class yet.")
        return redirect("staff:class_teacher_students")

    ctx = _card_context(request, student, staff_view=True)
    if ctx is None:
        messages.error(request, "No valid academic session or term found.")
        return redirect("staff:class_teacher_students")
    return render(request, "reports/teacher_student_report.html", ctx)


# -----------------------------------------------------------------------------
# BULK CLASS REPORT PDF
# -----------------------------------------------------------------------------

PDF_PHOTO_LIMIT = 25  # above this many cards, photos are left out to save server memory


@role_required([*STAFF_VIEWERS, User.Role.TEACHER])
def generate_bulk_class_report_pdf(request, class_arm_id, session_id, term_id):
    class_arm = get_object_or_404(
        ClassArm.objects.select_related("academic_class"), id=class_arm_id
    )
    session = get_object_or_404(AcademicSession, id=session_id)
    term = get_object_or_404(AcademicTerm, id=term_id)

    is_staff_admin = request.user.role in STAFF_VIEWERS
    if not (is_staff_admin or _is_class_teacher(request.user, class_arm.id)):
        raise PermissionDenied

    data = build_class_cards(class_arm, session, term, published_only=True)
    cards = data["cards"]

    # A class teacher cannot print cards for students whose results are blocked.
    if not is_staff_admin:
        blocked = set(
            ResultAccessControl.objects.filter(
                student__class_arm=class_arm, blocked=True
            ).values_list("student_id", flat=True)
        )
        cards = [c for c in cards if c["student"].id not in blocked]

    # Only active students get a printed card.
    cards = [c for c in cards if c["student"].active]

    include_photos = len(cards) <= PDF_PHOTO_LIMIT
    for card in cards:
        st = card["student"]
        photo = getattr(st, "passport", None) or getattr(st.user, "profile_picture", None)
        card["photo"] = image_data_uri(photo) if include_photos else ""

    school_info = School.objects.order_by("id").first()
    context = {
        "class_arm": class_arm,
        "session": session,
        "term": term,
        "class_population": data["class_population"],
        "assessments": data["assessments"],
        "max_total": data["max_total"],
        "students_data": cards,
        "school_info": school_info,
        "logo_uri": image_data_uri(school_info.logo) if school_info else "",
        "provisional": data["provisional"],
    }

    html_string = render_to_string("reports/bulk_report_card_pdf.html", context)

    # Imported here so the heavy PDF library loads only when a PDF is requested.
    from xhtml2pdf import pisa

    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html_string.encode("UTF-8")), result)
    if pdf.err:
        return HttpResponse("Error generating PDF", status=500)

    response = HttpResponse(result.getvalue(), content_type="application/pdf")
    filename = f"Report_Cards_{class_arm.academic_class.name}_{class_arm.name}.pdf"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


# -----------------------------------------------------------------------------
# ANNUAL REPORT CARD
# -----------------------------------------------------------------------------

class AnnualReportCardView(LoginRequiredMixin, View):
    def get(self, request, student_id, session_id):
        student = get_object_or_404(
            Student.objects.select_related("user", "class_arm", "class_arm__academic_class"),
            pk=student_id,
        )
        session = get_object_or_404(AcademicSession, pk=session_id)
        staff_view = _student_access(request.user, student)

        # Same fee block as the term card (this used to be missing).
        if not staff_view and not can_access_results(student):
            messages.warning(
                request,
                "Your result access has been restricted. Please contact the school accounts office.",
            )
            return redirect("students:dashboard")

        assessments = list(AssessmentType.objects.filter(active=True))
        max_total = sum((Decimal(str(a.score)) for a in assessments), Decimal("0")) or Decimal("100")

        results = Result.objects.filter(
            student_subject__student=student,
            result_sheet__academic_session=session,
            result_sheet__published=True,
            assessment__active=True,
        ).select_related("student_subject__class_subject__subject", "result_sheet__academic_term")

        subject_map = {}
        for res in results:
            slot = term_slot(res.result_sheet.academic_term.name)
            if slot is None:
                continue
            subject = res.student_subject.class_subject.subject
            entry = subject_map.setdefault(
                subject.id, {"subject": subject, "terms": {1: None, 2: None, 3: None}}
            )
            entry["terms"][slot] = (entry["terms"][slot] or Decimal("0")) + res.score

        # Students open the annual card once 3rd-term results are published.
        if not staff_view and not any(e["terms"][3] is not None for e in subject_map.values()):
            messages.warning(
                request, "Annual Report Cards are available once 3rd Term results are published."
            )
            return redirect("students:dashboard")

        if not subject_map and student.class_arm_id:
            for cs in ClassSubject.objects.filter(
                academic_class=student.class_arm.academic_class
            ).select_related("subject"):
                subject_map[cs.subject.id] = {
                    "subject": cs.subject, "terms": {1: None, 2: None, 3: None}
                }

        subject_results = []
        for entry in subject_map.values():
            t = entry["terms"]
            present = [v for v in t.values() if v is not None]
            # Average over the terms the student actually has, not always 3.
            annual_avg = (sum(present) / len(present)).quantize(Decimal("0.01")) if present else Decimal("0.00")
            g = calculate_grade(annual_avg, max_total)
            subject_results.append({
                "subject": entry["subject"],
                "first_term": t[1] if t[1] is not None else Decimal("0.00"),
                "second_term": t[2] if t[2] is not None else Decimal("0.00"),
                "third_term": t[3] if t[3] is not None else Decimal("0.00"),
                "has_first": t[1] is not None,
                "has_second": t[2] is not None,
                "has_third": t[3] is not None,
                "terms_counted": len(present),
                "annual_average": annual_avg,
                "grade": g["grade"],
                "remark": g["remark"],
            })
        subject_results.sort(key=lambda r: r["subject"].name.lower())

        graded = [r for r in subject_results if r["terms_counted"]]
        overall = (
            (sum(r["annual_average"] for r in graded) / len(graded)).quantize(Decimal("0.01"))
            if graded else Decimal("0.00")
        )
        og = calculate_grade(overall, max_total)

        # A promotion decision only makes sense once third term is in, and only while
        # the student is still in the class these results belong to.
        promotion_result = None
        has_third = any(r["has_third"] for r in subject_results)
        if has_third and student.class_arm_id and results.filter(
            student_subject__class_subject__academic_class=student.class_arm.academic_class
        ).exists():
            promotion_result = evaluate_student_annual_promotion(student, session)

        return render(request, "reports/annual_report.html", {
            "promotion_result": promotion_result,
            "student": student,
            "session": session,
            "subject_results": subject_results,
            "overall_annual_average": overall,
            "overall_grade": og["grade"],
            "overall_remark": og["remark"],
        })


# -----------------------------------------------------------------------------
# CLASS TEACHER'S STUDENT LIST
# -----------------------------------------------------------------------------

@login_required
@role_required([User.Role.TEACHER])
def class_teacher_students(request):
    teacher = Staff.objects.filter(user=request.user, active=True).first()
    class_teacher = (
        ClassTeacher.objects.filter(teacher=teacher, active=True).first() if teacher else None
    )

    students = []
    if class_teacher:
        students = Student.objects.filter(
            class_arm=class_teacher.class_arm, active=True
        ).select_related("user")

    return render(request, "staff/class_teacher_students1.html", {
        "class_teacher": class_teacher,
        "students": students,
    })
