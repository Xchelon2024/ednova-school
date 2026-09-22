from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)


from collections import Counter
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import ResultSheet, AssessmentType, StudentSubject, Result

from django.db import transaction
from django.contrib import messages


from apps.staff.models import Staff, TeacherSubject
from apps.students.models import Student, StudentSubject
from apps.academics.models import ClassSubject
from .models import ResultSheet, Result, AssessmentType




from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    ClassArm,
)
from apps.staff.models import ClassTeacher, Staff, TeacherSubject
from apps.students.models import Student, StudentSubject

from .forms import DomainAssessmentForm
from .models import (
    AssessmentType,
    ClassTeacherComment,
    DomainAssessment,
    Result,
    ResultSheet,
    StudentDomainAssessment,
)
from .report_utils import get_student_report_data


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
def result_dashboard(request):
    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set by the administrator.",
        )
        return redirect("dashboard")

    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")

    selected_term_id = request.GET.get("term") or request.POST.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm,
            pk=selected_term_id,
            academic_session=academic_session,
        )
    else:
        selected_term = get_active_term(academic_session)

    if not selected_term:
        messages.error(
            request,
            "No academic term is configured for this session.",
        )
        return redirect("dashboard")

    result_sheets = (
        ResultSheet.objects
        .filter(
            academic_session=academic_session,
            academic_term=selected_term,
        )
        .select_related(
            "teacher_subject__academic_class",
            "teacher_subject__class_arm",
            "teacher_subject__subject",
            "teacher_subject__teacher__user",
            "academic_term",
        )
        .order_by(
            "teacher_subject__academic_class",
            "teacher_subject__class_arm",
            "teacher_subject__subject",
        )
    )

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,
        "result_sheets": result_sheets,
    }

    return render(
        request,
        "results/dashboard.html",
        context,
    )


@login_required
def toggle_publish(request, result_sheet_id):
    if request.method != "POST":
        return redirect("results:dashboard")

    result_sheet = get_object_or_404(
        ResultSheet,
        pk=result_sheet_id,
    )

    result_sheet.published = not result_sheet.published
    result_sheet.save(update_fields=["published"])

    if result_sheet.published:
        messages.success(request, "Result sheet published successfully.")
    else:
        messages.success(request, "Result sheet unpublished successfully.")

    referer = request.META.get("HTTP_REFERER")
    return redirect(referer if referer else "results:dashboard")


@login_required
def bulk_publish(request):
    if request.method != "POST":
        return redirect("results:dashboard")

    sheet_ids = request.POST.getlist("sheet_ids")

    if not sheet_ids:
        messages.warning(
            request,
            "Please select at least one result sheet."
        )
        return redirect("results:dashboard")

    updated = ResultSheet.objects.filter(
        id__in=sheet_ids
    ).update(
        published=True
    )

    messages.success(
        request,
        f"{updated} result sheet(s) published successfully."
    )

    return redirect("results:dashboard")


@login_required
def toggle_result_publish(request, result_sheet_id):
    if request.method != "POST":
        return redirect("results:dashboard")

    result_sheet = get_object_or_404(
        ResultSheet,
        pk=result_sheet_id,
    )

    result_sheet.published = not result_sheet.published
    result_sheet.save(update_fields=["published"])

    return render(
        request,
        "results/partials/status_switch.html",
        {
            "sheet": result_sheet,
        },
    )


@login_required
def bulk_result_publish(request):
    if request.method != "POST":
        return redirect("results:dashboard")

    sheet_ids = request.POST.getlist("selected_sheets")
    action = request.POST.get("action")

    if not sheet_ids:
        messages.warning(
            request,
            "Please select at least one result sheet.",
        )
        return redirect(
            request.META.get(
                "HTTP_REFERER",
                "results:dashboard",
            )
        )

    if action == "publish":
        ResultSheet.objects.filter(
            id__in=sheet_ids,
        ).update(
            published=True,
        )
        messages.success(
            request,
            "Selected result sheets published successfully.",
        )
    elif action == "unpublish":
        ResultSheet.objects.filter(
            id__in=sheet_ids,
        ).update(
            published=False,
        )
        messages.success(
            request,
            "Selected result sheets unpublished successfully.",
        )

    return redirect(
        request.META.get(
            "HTTP_REFERER",
            "results:dashboard",
        )
    )


@login_required
def create_result_sheet(request, assignment_id):
    assignment = get_object_or_404(
        TeacherSubject.objects.select_related(
            "academic_class",
            "class_arm",
            "subject",
            "teacher",
        ),
        pk=assignment_id,
        active=True,
    )

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    term_id = request.GET.get("term")

    if not term_id:
        return redirect("results:dashboard")

    academic_term = get_object_or_404(
        AcademicTerm,
        pk=term_id,
        academic_session=academic_session,
    )

    result_sheet, created = ResultSheet.objects.get_or_create(
        teacher_subject=assignment,
        academic_session=academic_session,
        academic_term=academic_term,
    )

    return redirect("results:result_sheet", result_sheet_id=result_sheet.pk)


@login_required
def edit_result_sheet(request, result_sheet_id):
    result_sheet = get_object_or_404(
        ResultSheet.objects.select_related(
            "teacher_subject__academic_class",
            "teacher_subject__class_arm",
            "teacher_subject__subject",
            "teacher_subject__teacher__user",
            "academic_session",
            "academic_term",
        ),
        pk=result_sheet_id,
    )

    assignment = result_sheet.teacher_subject

    assessments = AssessmentType.objects.filter(
        active=True
    ).order_by("order")

    student_subjects = StudentSubject.objects.filter(
        class_subject__academic_class=assignment.academic_class,
        student__class_arm=assignment.class_arm,
        class_subject__subject=assignment.subject,
    ).select_related(
        "student__user",
        "class_subject__subject",
    )

    if request.method == "POST":
        for student_subject in student_subjects:
            for assessment in assessments:
                field_name = f"score_{student_subject.pk}_{assessment.pk}"
                score = request.POST.get(field_name)

                if score in ("", None):
                    continue

                try:
                    score = Decimal(score)
                except (InvalidOperation, ValueError):
                    continue

                if score < 0:
                    score = Decimal("0")

                if score > assessment.score:
                    score = Decimal(assessment.score)

                Result.objects.update_or_create(
                    result_sheet=result_sheet,
                    student_subject=student_subject,
                    assessment=assessment,
                    defaults={
                        "score": score,
                    },
                )

        return redirect(
            "results:result_sheet",
            result_sheet_id=result_sheet.pk,
        )

    existing_results = Result.objects.filter(
        result_sheet=result_sheet,
    )

    score_map = {
        (
            result.student_subject_id,
            result.assessment_id,
        ): result.score
        for result in existing_results
    }

    result_rows = []

    for student_subject in student_subjects:
        cells = []
        for assessment in assessments:
            value = score_map.get(
                (
                    student_subject.pk,
                    assessment.pk,
                )
            )
            cells.append({
                "assessment": assessment,
                "value": value if value is not None else "",
            })

        result_rows.append({
            "student_subject": student_subject,
            "cells": cells,
        })

    context = {
        "result_sheet": result_sheet,
        "assignment": assignment,
        "assessments": assessments,
        "result_rows": result_rows,
        "selected_session": result_sheet.academic_session,
        "selected_term": result_sheet.academic_term,
    }

    return render(
        request,
        "results/edit_result_sheet.html",
        context,
    )




@login_required
def result_sheet(request, result_sheet_id):
    result_sheet = get_object_or_404(
        ResultSheet.objects.select_related(
            "teacher_subject__academic_class",
            "teacher_subject__class_arm",
            "teacher_subject__subject",
            "teacher_subject__teacher__user",
            "academic_session",
            "academic_term",
        ),
        pk=result_sheet_id,
    )

    assessments = AssessmentType.objects.filter(
        active=True
    ).order_by("order")

    student_subjects = StudentSubject.objects.filter(
        class_subject__academic_class=result_sheet.teacher_subject.academic_class,
        student__class_arm=result_sheet.teacher_subject.class_arm,
        class_subject__subject=result_sheet.teacher_subject.subject,
    ).select_related(
        "student__user",
    )

    existing_results = Result.objects.filter(
        result_sheet=result_sheet,
    ).select_related(
        "student_subject",
        "assessment",
    )

    score_map = {
        (
            result.student_subject_id,
            result.assessment_id,
        ): result.score
        for result in existing_results
    }

    result_rows = []
    grade_counts = Counter({"A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "F": 0})

    for student_subject in student_subjects:
        cells = []
        total = 0.0

        for assessment in assessments:
            score = score_map.get(
                (
                    student_subject.pk,
                    assessment.pk,
                )
            )

            if score is not None:
                total += float(score)

            cells.append({
                "assessment": assessment,
                "score": score,
            })

        # Calculate Grade Tier
        if total >= 70:
            grade, tier_class = "A", "tier-excellent"
        elif total >= 60:
            grade, tier_class = "B", "tier-credit"
        elif total >= 50:
            grade, tier_class = "C", "tier-credit"
        elif total >= 45:
            grade, tier_class = "D", "tier-pass"
        elif total >= 40:
            grade, tier_class = "E", "tier-pass"
        else:
            grade, tier_class = "F", "tier-fail"

        grade_counts[grade] += 1

        result_rows.append({
            "student_subject": student_subject,
            "cells": cells,
            "total": total,
            "grade": grade,
            "tier_class": tier_class,
        })

    total_students = len(result_rows) or 1
    
    # Pre-calculate percentages for distribution UI
    distribution = [
        {"grade": "A (70-100)", "count": grade_counts["A"], "pct": round((grade_counts["A"] / total_students) * 100, 1), "color": "#2e7d32"},
        {"grade": "B (60-69)", "count": grade_counts["B"], "pct": round((grade_counts["B"] / total_students) * 100, 1), "color": "#1565c0"},
        {"grade": "C (50-59)", "count": grade_counts["C"], "pct": round((grade_counts["C"] / total_students) * 100, 1), "color": "#0288d1"},
        {"grade": "D (45-49)", "count": grade_counts["D"], "pct": round((grade_counts["D"] / total_students) * 100, 1), "color": "#ed6c02"},
        {"grade": "E (40-44)", "count": grade_counts["E"], "pct": round((grade_counts["E"] / total_students) * 100, 1), "color": "#f57c00"},
        {"grade": "F (0-39)",  "count": grade_counts["F"], "pct": round((grade_counts["F"] / total_students) * 100, 1), "color": "#d32f2f"},
    ]

    context = {
        "result_sheet": result_sheet,
        "assessments": assessments,
        "result_rows": result_rows,
        "distribution": distribution,
        "total_students": len(result_rows),
    }

    return render(
        request,
        "results/result_sheet.html",
        context,
    )




@login_required
def teacher_result_entry(request, assignment_id):
    teacher = get_object_or_404(
        Staff,
        user=request.user,
        active=True,
    )

    assignment = get_object_or_404(
        TeacherSubject.objects.select_related(
            "academic_class",
            "class_arm",
            "subject",
        ),
        pk=assignment_id,
        teacher=teacher,
        active=True,
    )

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    selected_term = get_active_term(academic_session)

    if not selected_term:
        messages.error(
            request,
            "No active academic term has been set.",
        )
        return redirect("staff:teacher_dashboard")

    result_sheet, created = ResultSheet.objects.get_or_create(
        teacher_subject=assignment,
        academic_session=academic_session,
        academic_term=selected_term,
        defaults={
            "published": False,
        },
    )

    # Fetch or locate the corresponding ClassSubject record for this class & subject
    class_subject = ClassSubject.objects.filter(
        academic_class=assignment.academic_class,
        subject=assignment.subject,
    ).first()

    # --------------------------------------------------------------------------
    # AUTO-SYNC MISSING STUDENTS
    # --------------------------------------------------------------------------
    if class_subject:
        # Fetch all active students currently assigned to this class and arm
        active_class_students = Student.objects.filter(
            academic_class=assignment.academic_class,
            class_arm=assignment.class_arm,
            active=True,
        )

        # Get existing student IDs that already have a mapping
        existing_mapped_student_ids = set(
            StudentSubject.objects.filter(
                class_subject=class_subject,
                student__in=active_class_students,
            ).values_list("student_id", flat=True)
        )

        # Bulk create StudentSubject mappings for newly added students
        unmapped_students = [
            student
            for student in active_class_students
            if student.id not in existing_mapped_student_ids
        ]

        if unmapped_students:
            StudentSubject.objects.bulk_create(
                [
                    StudentSubject(
                        student=student, class_subject=class_subject
                    )
                    for student in unmapped_students
                ]
            )

    assessments = AssessmentType.objects.filter(
        active=True,
    ).order_by("order")

    student_subjects = StudentSubject.objects.filter(
        class_subject__academic_class=assignment.academic_class,
        class_subject__subject=assignment.subject,
        student__class_arm=assignment.class_arm,
        student__active=True,
    ).select_related(
        "student__user",
        "student__class_arm",
        "class_subject__subject",
    ).order_by("student__registration_number")

    if request.method == "POST":
        if result_sheet.published:
            messages.error(
                request,
                "This result has already been published and cannot be edited.",
            )
            return redirect(
                "results:teacher_result_entry",
                assignment_id=assignment.id,
            )

        with transaction.atomic():
            for student_subject in student_subjects:
                for assessment in assessments:
                    field_name = f"score_{student_subject.id}_{assessment.id}"
                    raw_score = request.POST.get(field_name, "").strip()

                    if raw_score == "":
                        continue

                    try:
                        score = Decimal(raw_score)
                    except (ValueError, TypeError, InvalidOperation):
                        continue

                    if score < 0:
                        score = Decimal("0")

                    if score > assessment.score:
                        score = Decimal(str(assessment.score))

                    Result.objects.update_or_create(
                        result_sheet=result_sheet,
                        student_subject=student_subject,
                        assessment=assessment,
                        defaults={
                            "score": score,
                        },
                    )

        messages.success(
            request,
            "Results saved successfully.",
        )

        return redirect(
            "results:teacher_result_entry",
            assignment_id=assignment.id,
        )

    existing_results = Result.objects.filter(
        result_sheet=result_sheet,
    )

    result_map = {
        (
            result.student_subject_id,
            result.assessment_id,
        ): result.score
        for result in existing_results
    }

    result_rows = []

    for student_subject in student_subjects:
        cells = []
        for assessment in assessments:
            score = result_map.get(
                (
                    student_subject.id,
                    assessment.id,
                )
            )
            cells.append({
                "assessment": assessment,
                "score": score,
            })

        result_rows.append({
            "student_subject": student_subject,
            "cells": cells,
        })

    context = {
        "teacher": teacher,
        "assignment": assignment,
        "academic_session": academic_session,
        "selected_term": selected_term,
        "assessments": assessments,
        "result_rows": result_rows,
        "result_sheet": result_sheet,
    }

    return render(
        request,
        "results/teacher_result_entry.html",
        context,
    )













@login_required
def class_teacher_assessment(request, class_arm_id):
    teacher = get_object_or_404(
        Staff.objects.select_related("user"),
        user=request.user,
        active=True,
    )

    class_teacher = get_object_or_404(
        ClassTeacher.objects.select_related(
            "class_arm",
            "teacher",
        ),
        teacher=teacher,
        class_arm_id=class_arm_id,
        active=True,
    )

    class_arm = class_teacher.class_arm

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    terms = AcademicTerm.objects.filter(
        academic_session=academic_session,
    ).order_by("start_date")

    selected_term_id = request.GET.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm,
            pk=selected_term_id,
            academic_session=academic_session,
        )
    else:
        selected_term = get_active_term(academic_session)

    students = Student.objects.filter(
        academic_class=class_arm.academic_class,
        class_arm=class_arm,
        active=True,
    ).select_related("user").order_by("registration_number")

    assessments = DomainAssessment.objects.filter(active=True)

    psychomotor = assessments.filter(category="psychomotor").order_by("order", "name")
    affective = assessments.filter(category="affective").order_by("order", "name")

    existing = StudentDomainAssessment.objects.filter(
        student__in=students,
        academic_session=academic_session,
        academic_term=selected_term,
    )

    rating_map = {
        (
            item.student_id,
            item.assessment_id,
        ): item.rating
        for item in existing
    }

    psychomotor_rows = []
    affective_rows = []

    for student in students:
        psychomotor_completed = sum(
            1 for assessment in psychomotor
            if (student.pk, assessment.pk) in rating_map
        )

        affective_completed = sum(
            1 for assessment in affective
            if (student.pk, assessment.pk) in rating_map
        )

        psychomotor_rows.append({
            "student": student,
            "completed_count": psychomotor_completed,
            "total_count": psychomotor.count(),
            "completed": (
                psychomotor_completed == psychomotor.count()
                and psychomotor.count() > 0
            ),
        })

        affective_rows.append({
            "student": student,
            "completed_count": affective_completed,
            "total_count": affective.count(),
            "completed": (
                affective_completed == affective.count()
                and affective.count() > 0
            ),
        })

    context = {
        "teacher": teacher,
        "class_teacher": class_teacher,
        "class_arm": class_arm,
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,
        "psychomotor_rows": psychomotor_rows,
        "affective_rows": affective_rows,
        "assessments": assessments,
        "students": students,
    }

    return render(
        request,
        "results/class_teacher_assessment.html",
        context,
    )


@login_required
def domain_assessment_list(request):
    assessments = DomainAssessment.objects.order_by("category", "order")
    return render(
        request,
        "results/domain_assessment_list.html",
        {"assessments": assessments},
    )


@login_required
def domain_assessment_create(request):
    if request.method == "POST":
        form = DomainAssessmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Assessment domain created successfully.",
            )
            return redirect("results:domain_assessment_list")
    else:
        form = DomainAssessmentForm()

    return render(
        request,
        "results/domain_assessment_form.html",
        {
            "form": form,
            "title": "Create Assessment Domain",
        },
    )


@login_required
def domain_assessment_update(request, pk):
    assessment = get_object_or_404(DomainAssessment, pk=pk)

    if request.method == "POST":
        form = DomainAssessmentForm(request.POST, instance=assessment)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Assessment updated successfully.",
            )
            return redirect("results:domain_assessment_list")
    else:
        form = DomainAssessmentForm(instance=assessment)

    return render(
        request,
        "results/domain_assessment_form.html",
        {
            "form": form,
            "title": "Edit Assessment Domain",
        },
    )


@login_required
def student_domain_assessment(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related("user", "class_arm"),
        pk=student_id,
        active=True,
    )

    class_teacher = get_object_or_404(
        ClassTeacher.objects.select_related("teacher", "class_arm"),
        teacher__user=request.user,
        class_arm=student.class_arm,
        active=True,
    )

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by("start_date")
    selected_term_id = request.GET.get("term") or request.POST.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm,
            pk=selected_term_id,
            academic_session=academic_session,
        )
    else:
        selected_term = get_active_term(academic_session)

    category = request.GET.get("category", request.POST.get("category", "affective"))

    assessments = DomainAssessment.objects.filter(
        category=category,
        active=True,
    ).order_by("order", "name")

    if request.method == "POST":
        for assessment in assessments:
            raw_rating = request.POST.get(f"rating_{assessment.id}")
            if not raw_rating:
                continue

            try:
                rating = int(raw_rating)
            except ValueError:
                continue

            rating = max(1, min(5, rating))

            StudentDomainAssessment.objects.update_or_create(
                student=student,
                assessment=assessment,
                academic_session=academic_session,
                academic_term=selected_term,
                defaults={"rating": rating},
            )

        messages.success(
            request,
            "Student assessment saved successfully.",
        )
        return redirect("results:student_domain_assessment", student_id=student.id)

    existing = StudentDomainAssessment.objects.filter(
        student=student,
        academic_session=academic_session,
        academic_term=selected_term,
        assessment__in=assessments,
    )

    ratings = {item.assessment_id: item.rating for item in existing}
    for assessment in assessments:
        assessment.current_rating = ratings.get(assessment.id)

    rating_choices = [
        (1, "Poor"),
        (2, "Fair"),
        (3, "Good"),
        (4, "Very Good"),
        (5, "Excellent"),
    ]

    context = {
        "student": student,
        "class_arm": student.class_arm,
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,
        "category": category,
        "assessments": assessments,
        "ratings": ratings,
        "rating_values": range(1, 6),
        "rating_choices": rating_choices,
    }

    return render(
        request,
        "results/student_domain_assessment.html",
        context,
    )


@login_required
def domain_assessment(request, class_arm_id, term_id):
    class_arm = get_object_or_404(
        ClassArm.objects.select_related("academic_class"),
        pk=class_arm_id,
    )

    academic_term = get_object_or_404(
        AcademicTerm.objects.select_related("academic_session"),
        pk=term_id,
    )

    students = Student.objects.filter(
        class_arm=class_arm,
        active=True,
    ).select_related("user").order_by("user__first_name", "user__last_name")

    assessments = DomainAssessment.objects.filter(active=True).order_by(
        "category", "order", "name"
    )

    selected_student_id = request.GET.get("student")
    selected_student = None

    if selected_student_id:
        selected_student = get_object_or_404(
            Student,
            pk=selected_student_id,
            class_arm=class_arm,
            active=True,
        )

    if request.method == "POST":
        student_id = request.POST.get("student")
        selected_student = get_object_or_404(
            Student,
            pk=student_id,
            class_arm=class_arm,
            active=True,
        )

        with transaction.atomic():
            for assessment in assessments:
                rating = request.POST.get(f"rating_{assessment.id}")
                if not rating:
                    continue

                StudentDomainAssessment.objects.update_or_create(
                    student=selected_student,
                    academic_session=academic_term.academic_session,
                    academic_term=academic_term,
                    assessment=assessment,
                    defaults={"rating": rating},
                )

        messages.success(
            request,
            f"Domain assessments saved for {selected_student.full_name}.",
        )

        return redirect(
            "staff:domain_assessment",
            class_arm_id=class_arm.id,
            term_id=academic_term.id,
        )

    existing = {}

    

    if selected_student:
        records = StudentDomainAssessment.objects.filter(
            student=selected_student,
            academic_session=academic_term.academic_session,
            academic_term=academic_term,
        )
        existing = {record.assessment_id: record.rating for record in records}

    psychomotor = assessments.filter(category="psychomotor")
    affective = assessments.filter(category="affective")

    return render(
        request,
        "staff/domain_assessment.html",
        {
            "class_arm": class_arm,
            "academic_term": academic_term,
            "students": students,
            "selected_student": selected_student,
            "psychomotor": psychomotor,
            "affective": affective,
            "existing": existing,
        },
    )

@login_required
def class_teacher_comment(request, class_arm_id):
    teacher = get_object_or_404(
        Staff.objects.select_related("user"),
        user=request.user,
        active=True,
    )

    class_teacher = get_object_or_404(
        ClassTeacher.objects.select_related("class_arm"),
        teacher=teacher,
        class_arm_id=class_arm_id,
        active=True,
    )

    class_arm = class_teacher.class_arm
    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    selected_term = get_active_term(academic_session)

    if not selected_term:
        messages.error(
            request,
            "No active academic term has been set.",
        )
        return redirect("staff:teacher_dashboard")

    students = Student.objects.filter(
        academic_class=class_arm.academic_class,
        class_arm=class_arm,
        active=True,
    ).select_related("user").order_by("registration_number")

    if request.method == "POST":
        with transaction.atomic():
            for student in students:
                comment_text = request.POST.get(f"comment_{student.id}", "").strip()
                
                # Update or create the comment record for each student
                if comment_text:
                    ClassTeacherComment.objects.update_or_create(
                        student=student,
                        academic_session=academic_session,
                        academic_term=selected_term,
                        defaults={
                            "teacher": teacher,
                            "comment": comment_text,
                        },
                    )
                else:
                    # Optional: Remove empty comments if cleared
                    ClassTeacherComment.objects.filter(
                        student=student,
                        academic_session=academic_session,
                        academic_term=selected_term,
                    ).delete()

        messages.success( request, "Class teacher comments updated successfully.")
        return redirect(request.path)

    # Fetch existing comments mapping
    existing_comments = ClassTeacherComment.objects.filter(
        student__in=students,
        academic_session=academic_session,
        academic_term=selected_term,
    )
    comment_map = {comment.student_id: comment.comment for comment in existing_comments}

    comment_rows = [
        {
            "student": student,
            "comment": comment_map.get(student.id, ""),
        }
        for student in students
    ]

    context = {
        "teacher": teacher,
        "class_teacher": class_teacher,
        "class_arm": class_arm,
        "academic_session": academic_session,
        "selected_term": selected_term,
        "comment_rows": comment_rows,
        "students": students,
    }

    return render(
        request,
        "results/class_teacher_comment.html",
        context,
    )