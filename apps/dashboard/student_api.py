"""Everything the student dashboard shows. A student only ever gets their own data."""

from datetime import timedelta

from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views import View

from apps.academics.models import AcademicSession, AcademicTerm, ClassSubject, SchemeOfWork
from apps.accounts.models import User
from apps.communications.models import MessageThread
from apps.finance.models import Invoice
from apps.finance.services import can_access_results
from apps.reports.ranking import term_slot
from apps.results.models import Result
from apps.staff.models import TeacherSubject
from apps.students.models import Student
from core.models import SchoolCalendar


def term_status(session, term, today):
    """Week of the term, or why there is no school today."""
    if term and term.start_date <= today <= term.end_date:
        first_monday = term.start_date - timedelta(days=term.start_date.weekday())
        week = (today - first_monday).days // 7 + 1
        event = SchoolCalendar.objects.filter(academic_session=session, date=today, is_school_day=False).first()
        if event:
            return {"kind": "break", "title": event.name, "note": f"Week {week} of term. No school today."}
        note = "Enjoy your weekend." if today.weekday() >= 5 else "School is in session."
        return {"kind": "term", "title": f"Week {week}", "note": note}

    upcoming = AcademicTerm.objects.filter(start_date__gt=today).order_by("start_date").first()
    note = (
        f"{upcoming.get_name_display()} begins {upcoming.start_date:%A} {upcoming.start_date.day} {upcoming.start_date:%B}."
        if upcoming
        else "The resumption date has not been announced yet."
    )
    return {"kind": "holiday", "title": "On holiday", "note": note}


def week_of_term(term, today):
    """Week number while the term is running, otherwise None."""
    if not term or not term.start_date <= today <= term.end_date:
        return None
    first_monday = term.start_date - timedelta(days=term.start_date.weekday())
    return (today - first_monday).days // 7 + 1


def current_session_and_term():
    session = AcademicSession.objects.filter(is_current=True).first()
    term = AcademicTerm.objects.filter(academic_session=session, is_current=True).first() if session else None
    return session, term


def subjects_of(student):
    return (
        ClassSubject.objects.filter(academic_class=student.academic_class, active=True)
        .filter(Q(is_compulsory=True) | Q(students__student=student))
        .select_related("subject")
        .order_by("subject__name")
        .distinct()
    )


class StudentSchemeAPIView(View):
    """The current term's scheme of work, only for a subject the student offers."""

    def get(self, request, subject_id):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Unauthorized"}, status=401)
        student = Student.objects.filter(user=request.user).first()
        if request.user.role != User.Role.STUDENT or not student:
            return JsonResponse({"error": "This page is for students."}, status=403)
        if not subjects_of(student).filter(subject_id=subject_id).exists():
            return JsonResponse({"error": "This is not one of your subjects."}, status=404)

        _, term = current_session_and_term()
        scheme = SchemeOfWork.objects.filter(
            term=term, academic_class_id=student.academic_class_id, subject_id=subject_id
        ).first() if term else None
        return JsonResponse({
            "week": week_of_term(term, timezone.localdate()),
            "books": [b.strip() for b in scheme.recommended_books.splitlines() if b.strip()] if scheme else [],
            "weeks": [
                {"number": w.number, "topic": w.topic, "details": w.details, "objectives": w.objectives}
                for w in scheme.weeks.all()
            ] if scheme else [],
        })


def fees_of(student):
    """Every invoice and receipt for this student, across all terms (old debts still count)."""
    invoices = (
        Invoice.objects.filter(student=student)
        .select_related("fee_structure__academic_session", "fee_structure__academic_term")
        .prefetch_related("items", "payments__receipt")
        .order_by("-issue_date", "-id")
    )
    money = lambda value: f"{value:.2f}"
    rows, receipts, owing = [], [], 0
    for invoice in invoices:
        balance = invoice.balance
        owing += max(balance, 0)
        fee = invoice.fee_structure
        term = f"{fee.academic_term.get_name_display()}, {fee.academic_session.name}"
        rows.append({
            "id": invoice.id,
            "number": invoice.invoice_number,
            "term": term,
            "total": money(invoice.total_amount),
            "paid": money(invoice.amount_paid),
            "balance": money(balance),
            "due": invoice.due_date.isoformat() if invoice.due_date else None,
            "items": [{"name": i.name, "amount": money(i.amount)} for i in invoice.items.all()],
        })
        for payment in invoice.payments.all():
            receipt = getattr(payment, "receipt", None)
            if receipt:
                receipts.append({
                    "id": receipt.id,
                    "number": receipt.receipt_number,
                    "amount": money(payment.amount),
                    "date": payment.payment_date.isoformat(),
                    "method": payment.get_method_display(),
                })
    receipts.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    return {"owing": money(owing), "invoices": rows, "receipts": receipts}


def annual_report_of(student):
    """Link to the latest annual report card, or why there is none yet."""
    if not can_access_results(student):
        return {"url": None, "note": "Annual report is restricted. Please see the school accounts office."}

    published = (
        Result.objects.filter(
            student_subject__student=student,
            result_sheet__published=True,
            assessment__active=True,
        )
        .values_list(
            "result_sheet__academic_session_id",
            "result_sheet__academic_session__name",
            "result_sheet__academic_term__name",
        )
        .distinct()
    )
    third_terms = sorted((name, sid) for sid, name, term in published if term_slot(term) == 3)
    if not third_terms:
        return {"url": None, "note": "Annual report opens after third term results are published."}

    name, session_id = third_terms[-1]
    return {"url": f"/reports/reports/annual/{student.id}/{session_id}/", "session": name, "note": ""}


class StudentDashboardAPIView(View):
    def get(self, request):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Unauthorized"}, status=401)
        if request.user.role != User.Role.STUDENT:
            return JsonResponse({"error": "This page is for students."}, status=403)

        student = Student.objects.select_related("academic_class", "class_arm").filter(user=request.user).first()
        if not student:
            return JsonResponse({"error": "Your account is not linked to a student record. Please tell the school office."}, status=404)

        session, term = current_session_and_term()
        class_subjects = subjects_of(student)
        teachers = {
            t.subject_id: t.teacher.full_name
            for t in TeacherSubject.objects.filter(class_arm=student.class_arm, active=True).select_related("teacher__user")
        }

        threads = MessageThread.objects.filter(student=student)
        recent = []
        for thread in threads.order_by("-updated_at")[:5]:
            last = thread.messages.order_by("-created_at").first()
            recent.append({
                "id": thread.id,
                "subject": thread.subject,
                "preview": last.body[:120] if last else "",
                "unread": not thread.is_read_by_student,
                "date": thread.updated_at.isoformat(),
            })

        arm = f"{student.academic_class.name} {student.class_arm.name}" if student.class_arm else ""
        return JsonResponse({
            "classLabel": arm,
            "session": session.name if session else None,
            "term": term.get_name_display() if term else None,
            "status": term_status(session, term, timezone.localdate()),
            "subjects": [
                {"id": cs.subject_id, "name": cs.subject.name, "teacher": teachers.get(cs.subject_id, "")} for cs in class_subjects
            ],
            "messages": recent,
            "fees": fees_of(student),
            "annualReport": annual_report_of(student),
            "unread": threads.filter(is_read_by_student=False).count(),
        })
