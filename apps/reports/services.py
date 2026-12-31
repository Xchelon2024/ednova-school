"""
Report card logic in ONE place.

Every report view (student card, teacher preview, bulk print, the React API)
calls build_class_cards() / build_report_card(), so grades, averages and
positions can never disagree between screens.

Fairness rules
- Grades use apps.results.grading.calculate_grade (WAEC style, A1 to F9).
- A subject's percentage = total / sum of ACTIVE assessment maximums.
- The overall average is the mean of the subject percentages.
- Only ACTIVE assessments are counted.
- A student is ranked only when every subject they offer has results.
  Others show "Pending", and the card is marked provisional.
"""
from collections import defaultdict
from decimal import Decimal

from django.db.models import Count, Q

from apps.academics.models import AcademicSession, AcademicTerm
from apps.attendance.models import AttendanceRecord
from apps.results.grading import calculate_grade
from apps.results.models import AssessmentType, ClassTeacherComment, Result
from apps.results.report_utils import get_domain_ratings
from apps.students.models import Student, StudentSubject

from .ranking import ordinal, rank_students


def current_session():
    return (
        AcademicSession.objects.filter(is_current=True).first()
        or AcademicSession.objects.filter(is_active=True).first()
        or AcademicSession.objects.last()
    )


def resolve_session_term(session_id=None, term_id=None):
    """Pick session and term from optional ids, falling back to the current ones."""
    session = term = None
    if term_id and str(term_id).isdigit():
        term = AcademicTerm.objects.filter(pk=term_id).first()
    if session_id and str(session_id).isdigit():
        session = AcademicSession.objects.filter(pk=session_id).first()
    if term and not session:
        session = term.academic_session
    if not session:
        session = current_session()
    if term and session and term.academic_session_id != session.id:
        term = None
    if session and not term:
        term = (
            AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
            or AcademicTerm.objects.filter(academic_session=session, is_active=True).first()
            or AcademicTerm.objects.filter(academic_session=session).last()
        )
    return session, term


def fee_totals(student_ids, session, term):
    """{student_id: {"billed": Decimal, "paid": Decimal}} using ONE invoice query."""
    from apps.finance.models import Invoice

    totals = defaultdict(lambda: {"billed": Decimal("0"), "paid": Decimal("0")})
    invoices = Invoice.objects.filter(
        student_id__in=list(student_ids),
        fee_structure__academic_session=session,
        fee_structure__academic_term=term,
    )
    for inv in invoices:
        totals[inv.student_id]["billed"] += Decimal(str(inv.total_amount))
        totals[inv.student_id]["paid"] += Decimal(str(inv.amount_paid))
    return totals


def build_class_cards(class_arm, session, term, *, published_only=True, only_ids=None):
    """
    Build report cards for a whole class arm using a fixed number of queries.

    only_ids: build cards just for these student ids (positions are still
    worked out across the whole class).
    """
    only_ids = set(only_ids) if only_ids is not None else None

    student_q = Q(active=True)
    if only_ids:
        student_q |= Q(pk__in=only_ids)
    students = list(
        Student.objects.filter(class_arm=class_arm)
        .filter(student_q)
        .select_related("user", "class_arm", "class_arm__academic_class")
        .order_by("user__last_name", "user__first_name")
    )
    class_population = sum(1 for s in students if s.active)

    assessments = list(AssessmentType.objects.filter(active=True).order_by("order"))
    max_total = sum((Decimal(str(a.score)) for a in assessments), Decimal("0")) or Decimal("100")


    results = Result.objects.filter(
        student_subject__student__in=students,
        result_sheet__academic_session=session,
        result_sheet__academic_term=term,
        assessment__active=True,
    ).select_related("student_subject__class_subject__subject")
    if published_only:
        results = results.filter(result_sheet__published=True)

    by_student = defaultdict(dict)
    for res in results:
        subject = res.student_subject.class_subject.subject
        entry = by_student[res.student_subject.student_id].setdefault(
            subject.id, {"subject": subject, "scores": {}, "total": Decimal("0")}
        )
        entry["scores"][res.assessment_id] = res.score
        entry["total"] += res.score

    offered = {
        row["student_id"]: row["n"]
        for row in StudentSubject.objects.filter(
            student__in=students,
            class_subject__academic_class=class_arm.academic_class,
        )
        .values("student_id")
        .annotate(n=Count("id"))
    }

    rows_by_student, averages, complete_ids = {}, {}, set()
    for st in students:
        entries = sorted(
            by_student.get(st.id, {}).values(),
            key=lambda e: e["subject"].name.lower(),
        )
        rows = []
        for e in entries:
            g = calculate_grade(e["total"], max_total)
            rows.append({
                "subject": e["subject"],
                "cells": [
                    {"assessment": a, "score": e["scores"].get(a.id, "-")}
                    for a in assessments
                ],
                "total": e["total"],
                "average": float(g["percentage"]),
                "grade": g["grade"],
                "remark": g["remark"],
            })
        rows_by_student[st.id] = rows
        if rows:
            averages[st.id] = round(sum(r["average"] for r in rows) / len(rows), 2)
            if len(rows) >= offered.get(st.id, 0):
                complete_ids.add(st.id)

    positions = rank_students(averages, complete_ids)

    # Position in each subject, among classmates with a published score in it.
    subject_scores = defaultdict(dict)
    for sid, rows in rows_by_student.items():
        for row in rows:
            subject_scores[row["subject"].id][sid] = row["average"]
    for subject_id, scores in subject_scores.items():
        places = rank_students(scores, set(scores))
        for sid in scores:
            for row in rows_by_student[sid]:
                if row["subject"].id == subject_id:
                    row["position"] = ordinal(places[sid])

    incomplete_count = sum(1 for s in students if s.active and s.id not in complete_ids)

    targets = [s for s in students if only_ids is None or s.id in only_ids]

    attendance = defaultdict(dict)
    for row in (
        AttendanceRecord.objects.filter(
            student__in=targets, academic_session=session, academic_term=term
        )
        .values("student_id", "status")
        .annotate(n=Count("id"))
    ):
        attendance[row["student_id"]][row["status"]] = row["n"]

    domains = get_domain_ratings(targets, session, term)
    comments = {
        c.student_id: c.comment
        for c in ClassTeacherComment.objects.filter(
            student__in=targets, academic_session=session, academic_term=term
        )
    }

    cards = []
    for st in targets:
        rows = rows_by_student[st.id]
        avg = averages.get(st.id)
        grade = calculate_grade(avg, 100) if avg is not None else {"grade": "", "remark": ""}
        counts = attendance.get(st.id, {})
        d = domains.get(st.id, {"affective": [], "psychomotor": []})
        pos = positions.get(st.id)
        if pos:
            label = ordinal(pos)
        else:
            label = "Pending" if rows else "-"
        cards.append({
            "student": st,
            "report_rows": rows,
            "subject_count": len(rows),
            "missing_subjects": max(offered.get(st.id, 0) - len(rows), 0),
            "overall_total": sum((r["total"] for r in rows), Decimal("0")),
            "overall_average": avg if avg is not None else 0.0,
            "overall_grade": grade["grade"],
            "overall_remark": grade["remark"],
            "student_position": pos if pos else label,
            "position_label": label,
            "position_pending": bool(rows) and not pos,
            "school_days": sum(counts.values()),
            "days_present": counts.get("present", 0),
            "days_absent": counts.get("absent", 0),
            "times_late": counts.get("late", 0),
            "affective_ratings": d["affective"],
            "psychomotor_ratings": d["psychomotor"],
            "teacher_remark": comments.get(st.id, ""),
        })

    return {
        "cards": cards,
        "assessments": assessments,
        "max_total": max_total,
        "class_population": class_population,
        "incomplete_count": incomplete_count,
        "provisional": (not published_only) or incomplete_count > 0,
    }


def build_report_card(student, session, term, *, published_only=True):
    """One student's card (same numbers as the class print). Returns (card, shared_data)."""
    data = build_class_cards(
        student.class_arm, session, term,
        published_only=published_only, only_ids={student.id},
    )
    card = data["cards"][0] if data["cards"] else None
    return card, data
