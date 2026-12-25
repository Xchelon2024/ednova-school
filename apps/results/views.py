from collections import Counter
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import AcademicSession, AcademicTerm, ClassArm, ClassSubject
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


import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify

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


# -----------------------------------------------------------------------------
# RESULT DASHBOARD & PUBLISHING (ADMIN ONLY)
# -----------------------------------------------------------------------------


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def result_dashboard(request):
    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request, "No active academic session has been set by the administrator."
        )
        return redirect("dashboard")

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by(
        "start_date"
    )
    selected_term_id = request.GET.get("term") or request.POST.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm, pk=selected_term_id, academic_session=academic_session
        )
    else:
        selected_term = get_active_term(academic_session)

    if not selected_term:
        messages.error(request, "No academic term is configured for this session.")
        return redirect("dashboard")

    print("DASHBOARD RAN", selected_term, TeacherSubject.objects.filter(active=True, teacher__active=True).count())
    wanted = TeacherSubject.objects.filter(active=True, teacher__active=True)
    have = set(
        ResultSheet.objects.filter(
            academic_session=academic_session, academic_term=selected_term
        ).values_list("teacher_subject_id", flat=True)
    )
    ResultSheet.objects.bulk_create(
        [
            ResultSheet(
                teacher_subject=ts,
                academic_session=academic_session,
                academic_term=selected_term,
            )
            for ts in wanted
            if ts.id not in have
        ]
    )

    result_sheets = (
        ResultSheet.objects.filter(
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

    return render(request, "results/dashboard.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def toggle_publish(request, result_sheet_id):
    if request.method != "POST":
        return redirect("results:dashboard")

    result_sheet = get_object_or_404(ResultSheet, pk=result_sheet_id)
    result_sheet.published = not result_sheet.published
    result_sheet.save(update_fields=["published"])

    status_str = "published" if result_sheet.published else "unpublished"
    messages.success(request, f"Result sheet {status_str} successfully.")

    referer = request.META.get("HTTP_REFERER")
    return redirect(referer if referer else "results:dashboard")


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def bulk_publish(request):
    if request.method != "POST":
        return redirect("results:dashboard")

    sheet_ids = request.POST.getlist("sheet_ids") or request.POST.getlist("selected_sheets")
    action = request.POST.get("action", "publish")

    if not sheet_ids:
        messages.warning(request, "Please select at least one result sheet.")
        return redirect("results:dashboard")

    publish_state = True if action == "publish" else False
    updated = ResultSheet.objects.filter(id__in=sheet_ids).update(published=publish_state)

    messages.success(
        request, f"{updated} result sheet(s) updated successfully."
    )
    return redirect("results:dashboard")


# -----------------------------------------------------------------------------
# RESULT SHEETS & SCORE ENTRY (TEACHERS & ADMINS)
# -----------------------------------------------------------------------------


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def create_result_sheet(request, assignment_id):
    assignment = get_object_or_404(
        TeacherSubject.objects.select_related(
            "academic_class", "class_arm", "subject", "teacher"
        ),
        pk=assignment_id,
        active=True,
    )

    academic_session = get_active_session()
    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("staff:teacher_dashboard")

    term_id = request.GET.get("term")
    if not term_id:
        return redirect("results:dashboard")

    academic_term = get_object_or_404(
        AcademicTerm, pk=term_id, academic_session=academic_session
    )

    result_sheet, created = ResultSheet.objects.get_or_create(
        teacher_subject=assignment,
        academic_session=academic_session,
        academic_term=academic_term,
    )

    return redirect("results:result_sheet", result_sheet_id=result_sheet.pk)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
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
    assessments = AssessmentType.objects.filter(active=True).order_by("order")

    student_subjects = StudentSubject.objects.filter(
        class_subject__academic_class=assignment.academic_class,
        student__class_arm=assignment.class_arm,
        class_subject__subject=assignment.subject,
    ).select_related("student__user", "class_subject__subject")

    if request.method == "POST":
        with transaction.atomic():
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

                    score = max(Decimal("0"), min(Decimal(str(assessment.score)), score))

                    Result.objects.update_or_create(
                        result_sheet=result_sheet,
                        student_subject=student_subject,
                        assessment=assessment,
                        defaults={"score": score},
                    )

        messages.success(request, "Result sheet updated successfully.")
        return redirect("results:result_sheet", result_sheet_id=result_sheet.pk)

    existing_results = Result.objects.filter(result_sheet=result_sheet)
    score_map = {
        (res.student_subject_id, res.assessment_id): res.score
        for res in existing_results
    }

    result_rows = []
    for student_subject in student_subjects:
        cells = [
            {
                "assessment": assessment,
                "value": score_map.get((student_subject.pk, assessment.pk), ""),
            }
            for assessment in assessments
        ]
        result_rows.append({"student_subject": student_subject, "cells": cells})

    context = {
        "result_sheet": result_sheet,
        "assignment": assignment,
        "assessments": assessments,
        "result_rows": result_rows,
        "selected_session": result_sheet.academic_session,
        "selected_term": result_sheet.academic_term,
    }

    return render(request, "results/edit_result_sheet.html", context)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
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

    assessments = AssessmentType.objects.filter(active=True).order_by("order")

    student_subjects = StudentSubject.objects.filter(
        class_subject__academic_class=result_sheet.teacher_subject.academic_class,
        student__class_arm=result_sheet.teacher_subject.class_arm,
        class_subject__subject=result_sheet.teacher_subject.subject,
    ).select_related("student__user")

    existing_results = Result.objects.filter(result_sheet=result_sheet).select_related(
        "student_subject", "assessment"
    )

    score_map = {
        (res.student_subject_id, res.assessment_id): res.score
        for res in existing_results
    }

    result_rows = []
    grade_counts = Counter({"A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "F": 0})

    for student_subject in student_subjects:
        cells = []
        total = 0.0

        for assessment in assessments:
            score = score_map.get((student_subject.pk, assessment.pk))
            if score is not None:
                total += float(score)
            cells.append({"assessment": assessment, "score": score})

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
    distribution = [
        {"grade": "A (70-100)", "count": grade_counts["A"], "pct": round((grade_counts["A"] / total_students) * 100, 1), "color": "#2e7d32"},
        {"grade": "B (60-69)", "count": grade_counts["B"], "pct": round((grade_counts["B"] / total_students) * 100, 1), "color": "#1565c0"},
        {"grade": "C (50-59)", "count": grade_counts["C"], "pct": round((grade_counts["C"] / total_students) * 100, 1), "color": "#0288d1"},
        {"grade": "D (45-49)", "count": grade_counts["D"], "pct": round((grade_counts["D"] / total_students) * 100, 1), "color": "#ed6c02"},
        {"grade": "E (40-44)", "count": grade_counts["E"], "pct": round((grade_counts["E"] / total_students) * 100, 1), "color": "#f57c00"},
        {"grade": "F (0-39)", "count": grade_counts["F"], "pct": round((grade_counts["F"] / total_students) * 100, 1), "color": "#d32f2f"},
    ]

    context = {
        "result_sheet": result_sheet,
        "assessments": assessments,
        "result_rows": result_rows,
        "distribution": distribution,
        "total_students": len(result_rows),
    }

    return render(request, "results/result_sheet.html", context)









import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def export_result_sheet_excel(request, sheet_id):
    result_sheet = get_object_or_404(
        ResultSheet.objects.select_related(
            "teacher_subject__academic_class",
            "teacher_subject__class_arm",
            "teacher_subject__subject",
            "teacher_subject__teacher__user",
            "academic_session",
            "academic_term",
        ),
        pk=sheet_id,
    )
    if (
        request.user.role == User.Role.TEACHER
        and result_sheet.teacher_subject.teacher.user_id != request.user.id
    ):
        return HttpResponse("You are not assigned to this subject.", status=403)

    assessments = list(AssessmentType.objects.filter(active=True).order_by("order"))

    student_subjects = (
        StudentSubject.objects.filter(
            class_subject__academic_class=result_sheet.teacher_subject.academic_class,
            student__class_arm=result_sheet.teacher_subject.class_arm,
            class_subject__subject=result_sheet.teacher_subject.subject,
        )
        .select_related("student__user")
        .order_by("student__registration_number")
    )

    existing_results = Result.objects.filter(result_sheet=result_sheet).select_related(
        "student_subject", "assessment"
    )
    score_map = {
        (res.student_subject_id, res.assessment_id): res.score
        for res in existing_results
    }

    # --- Build Workbook ---
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Score Sheet"

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    sub_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    title_font = Font(name="Calibri", size=14, bold=True, color="0F172A")
    meta_font = Font(name="Calibri", size=10, bold=True, color="334155")
    th_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    sub_th_font = Font(name="Calibri", size=9, bold=True, color="1E3A8A")
    cell_font = Font(name="Calibri", size=10, color="0F172A")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")

    thin_side = Side(style="thin", color="CBD5E1")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    total_cols = 4 + len(assessments) + 2  # S/N, Name, Adm No, Sex + Assessments + Total + Grade
    last_col_letter = get_column_letter(total_cols)

    # Title & Metadata Rows
    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = f"{result_sheet.teacher_subject.subject.name.upper()} — SUBJECT SCORE SHEET"
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 24

    ws.merge_cells(f"A2:{last_col_letter}2")
    ws["A2"] = (
        f"Class: {result_sheet.teacher_subject.academic_class} | "
        f"Arm: {result_sheet.teacher_subject.class_arm} | "
        f"Session: {result_sheet.academic_session} | "
        f"Term: {result_sheet.academic_term.name} | "
        f"Teacher: {result_sheet.teacher_subject.teacher.user.get_full_name()}"
    )
    ws["A2"].font = meta_font
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 18

    # Table Header Rows (Row 4 & Row 5)
    header_row = 4
    sub_row = 5

    fixed_headers = ["S/N", "Student Name", "Admission No.", "Sex"]
    for idx, label in enumerate(fixed_headers, start=1):
        ws.merge_cells(start_row=header_row, start_column=idx, end_row=sub_row, end_column=idx)
        cell = ws.cell(row=header_row, column=idx, value=label)
        cell.font = th_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=sub_row, column=idx).fill = header_fill

    for i, asm in enumerate(assessments):
        col = 5 + i
        top_cell = ws.cell(row=header_row, column=col, value=asm.name.upper())
        top_cell.font = th_font
        top_cell.fill = header_fill
        top_cell.alignment = Alignment(horizontal="center", vertical="center")

        max_cell = ws.cell(row=sub_row, column=col, value=f"/ {asm.score}")
        max_cell.font = sub_th_font
        max_cell.fill = sub_fill
        max_cell.alignment = Alignment(horizontal="center", vertical="center")

    total_col = 5 + len(assessments)
    grade_col = total_col + 1

    for col, label in [(total_col, "Total (/100)"), (grade_col, "Grade")]:
        ws.merge_cells(start_row=header_row, start_column=col, end_row=sub_row, end_column=col)
        c = ws.cell(row=header_row, column=col, value=label)
        c.font = th_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=sub_row, column=col).fill = header_fill

    for r in (header_row, sub_row):
        for c in range(1, total_cols + 1):
            ws.cell(row=r, column=c).border = border

    # Student Data Rows
    start_data_row = 6
    first_asm_letter = get_column_letter(5)
    last_asm_letter = get_column_letter(4 + len(assessments)) if assessments else first_asm_letter
    total_col_letter = get_column_letter(total_col)

    for idx, ss in enumerate(student_subjects, start=1):
        r = start_data_row + idx - 1
        student = ss.student

        ws.cell(row=r, column=1, value=idx).alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=2, value=student.user.get_full_name()).font = bold_font
        ws.cell(row=r, column=3, value=student.registration_number).alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=4, value=student.get_gender_display()).alignment = Alignment(horizontal="center")

        for i, asm in enumerate(assessments):
            col = 5 + i
            val = score_map.get((ss.pk, asm.pk))
            score_cell = ws.cell(row=r, column=col, value=float(val) if val is not None else None)
            score_cell.alignment = Alignment(horizontal="center")
            score_cell.number_format = "0.00"

        total_cell = ws.cell(
            row=r,
            column=total_col,
            value=f"=SUM({first_asm_letter}{r}:{last_asm_letter}{r})" if assessments else 0,
        )
        total_cell.font = bold_font
        total_cell.alignment = Alignment(horizontal="center")
        total_cell.number_format = "0.00"

        grade_formula = (
            f'=IF({total_col_letter}{r}>=70,"A",'
            f'IF({total_col_letter}{r}>=60,"B",'
            f'IF({total_col_letter}{r}>=50,"C",'
            f'IF({total_col_letter}{r}>=45,"D",'
            f'IF({total_col_letter}{r}>=40,"E","F")))))'
        )
        grade_cell = ws.cell(row=r, column=grade_col, value=grade_formula)
        grade_cell.font = bold_font
        grade_cell.alignment = Alignment(horizontal="center")

        for c in range(1, total_cols + 1):
            cell = ws.cell(row=r, column=c)
            if c not in (2, total_col, grade_col):
                cell.font = cell_font
            cell.border = border
            if idx % 2 == 0:
                cell.fill = zebra_fill

    # Column widths
    col_widths = {1: 6, 2: 30, 3: 18, 4: 10}
    for i in range(len(assessments)):
        col_widths[5 + i] = 15
    col_widths[total_col] = 13
    col_widths[grade_col] = 9

    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    filename = (
        f"{slugify(result_sheet.teacher_subject.subject.name)}_"
        f"{slugify(result_sheet.teacher_subject.class_arm.name)}_"
        f"{slugify(result_sheet.academic_term.name)}_ScoreSheet.xlsx"
    )
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response























@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def teacher_result_entry(request, assignment_id):
    teacher = get_object_or_404(Staff, user=request.user, active=True)

    assignment = get_object_or_404(
        TeacherSubject.objects.select_related(
            "academic_class", "class_arm", "subject"
        ),
        pk=assignment_id,
        teacher=teacher,
        active=True,
    )

    academic_session = get_active_session()
    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("staff:teacher_dashboard")

    selected_term = get_active_term(academic_session)
    if not selected_term:
        messages.error(request, "No active academic term has been set.")
        return redirect("staff:teacher_dashboard")

    result_sheet, created = ResultSheet.objects.get_or_create(
        teacher_subject=assignment,
        academic_session=academic_session,
        academic_term=selected_term,
        defaults={"published": False},
    )

    class_subject = ClassSubject.objects.filter(
        academic_class=assignment.academic_class,
        subject=assignment.subject,
    ).first()

    # Auto-Sync Missing Students
    if class_subject:
        active_class_students = Student.objects.filter(
            academic_class=assignment.academic_class,
            class_arm=assignment.class_arm,
            active=True,
        )

        existing_mapped_student_ids = set(
            StudentSubject.objects.filter(
                class_subject=class_subject,
                student__in=active_class_students,
            ).values_list("student_id", flat=True)
        )

        unmapped_students = [
            st for st in active_class_students if st.id not in existing_mapped_student_ids
        ]

        if unmapped_students:
            StudentSubject.objects.bulk_create(
                [
                    StudentSubject(student=st, class_subject=class_subject)
                    for st in unmapped_students
                ]
            )

    assessments = AssessmentType.objects.filter(active=True).order_by("order")

    student_subjects = StudentSubject.objects.filter(
        class_subject__academic_class=assignment.academic_class,
        class_subject__subject=assignment.subject,
        student__class_arm=assignment.class_arm,
        student__active=True,
    ).select_related(
        "student__user", "student__class_arm", "class_subject__subject"
    ).order_by("student__registration_number")

    if request.method == "POST":
        if result_sheet.published:
            messages.error(
                request, "This result sheet is published and cannot be edited."
            )
            return redirect("results:teacher_result_entry", assignment_id=assignment.id)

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

                    score = max(Decimal("0"), min(Decimal(str(assessment.score)), score))

                    Result.objects.update_or_create(
                        result_sheet=result_sheet,
                        student_subject=student_subject,
                        assessment=assessment,
                        defaults={"score": score},
                    )

        messages.success(request, "Results saved successfully.")
        return redirect("results:teacher_result_entry", assignment_id=assignment.id)

    existing_results = Result.objects.filter(result_sheet=result_sheet)
    result_map = {
        (res.student_subject_id, res.assessment_id): res.score
        for res in existing_results
    }

    result_rows = []
    for student_subject in student_subjects:
        cells = [
            {
                "assessment": assessment,
                "score": result_map.get((student_subject.id, assessment.id)),
            }
            for assessment in assessments
        ]
        result_rows.append({"student_subject": student_subject, "cells": cells})

    context = {
        "teacher": teacher,
        "assignment": assignment,
        "academic_session": academic_session,
        "selected_term": selected_term,
        "assessments": assessments,
        "result_rows": result_rows,
        "result_sheet": result_sheet,
    }

    return render(request, "results/teacher_result_entry.html", context)


# -----------------------------------------------------------------------------
# DOMAIN ASSESSMENTS (AFFECTIVE / PSYCHOMOTOR)
# -----------------------------------------------------------------------------


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def domain_assessment_list(request):
    assessments = DomainAssessment.objects.order_by("category", "order")
    return render(
        request, "results/domain_assessment_list.html", {"assessments": assessments}
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def domain_assessment_create(request):
    if request.method == "POST":
        form = DomainAssessmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Assessment domain created successfully.")
            return redirect("results:domain_assessment_list")
    else:
        form = DomainAssessmentForm()

    return render(
        request,
        "results/domain_assessment_form.html",
        {"form": form, "title": "Create Assessment Domain"},
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def domain_assessment_update(request, pk):
    assessment = get_object_or_404(DomainAssessment, pk=pk)

    if request.method == "POST":
        form = DomainAssessmentForm(request.POST, instance=assessment)
        if form.is_valid():
            form.save()
            messages.success(request, "Assessment domain updated successfully.")
            return redirect("results:domain_assessment_list")
    else:
        form = DomainAssessmentForm(instance=assessment)

    return render(
        request,
        "results/domain_assessment_form.html",
        {"form": form, "title": "Edit Assessment Domain"},
    )


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_teacher_assessment(request, class_arm_id):
    teacher = get_object_or_404(Staff.objects.select_related("user"), user=request.user, active=True)

    class_teacher = get_object_or_404(
        ClassTeacher.objects.select_related("class_arm", "teacher"),
        teacher=teacher,
        class_arm_id=class_arm_id,
        active=True,
    )

    class_arm = class_teacher.class_arm
    academic_session = get_active_session()

    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("staff:teacher_dashboard")

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by("start_date")
    selected_term_id = request.GET.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm, pk=selected_term_id, academic_session=academic_session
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

    rating_map = {(item.student_id, item.assessment_id): item.rating for item in existing}

    psychomotor_rows = []
    affective_rows = []

    for st in students:
        p_comp = sum(1 for ass in psychomotor if (st.pk, ass.pk) in rating_map)
        a_comp = sum(1 for ass in affective if (st.pk, ass.pk) in rating_map)

        psychomotor_rows.append({
            "student": st,
            "completed_count": p_comp,
            "total_count": psychomotor.count(),
            "completed": (p_comp == psychomotor.count() and psychomotor.count() > 0),
        })

        affective_rows.append({
            "student": st,
            "completed_count": a_comp,
            "total_count": affective.count(),
            "completed": (a_comp == affective.count() and affective.count() > 0),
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

    return render(request, "results/class_teacher_assessment.html", context)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def student_domain_assessment(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related("user", "class_arm"), pk=student_id, active=True
    )

    class_teacher = get_object_or_404(
        ClassTeacher.objects.select_related("teacher", "class_arm"),
        teacher__user=request.user,
        class_arm=student.class_arm,
        active=True,
    )

    academic_session = get_active_session()
    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("staff:teacher_dashboard")

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by("start_date")
    selected_term_id = request.GET.get("term") or request.POST.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm, pk=selected_term_id, academic_session=academic_session
        )
    else:
        selected_term = get_active_term(academic_session)

    category = request.GET.get("category", request.POST.get("category", "affective"))
    assessments = DomainAssessment.objects.filter(
        category=category, active=True
    ).order_by("order", "name")

    if request.method == "POST":
        with transaction.atomic():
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

        messages.success(request, "Student assessment saved successfully.")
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

    rating_choices = [(1, "Poor"), (2, "Fair"), (3, "Good"), (4, "Very Good"), (5, "Excellent")]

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

    return render(request, "results/student_domain_assessment.html", context)


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def domain_assessment(request, class_arm_id, term_id):
    class_arm = get_object_or_404(ClassArm.objects.select_related("academic_class"), pk=class_arm_id)
    academic_term = get_object_or_404(AcademicTerm.objects.select_related("academic_session"), pk=term_id)

    students = Student.objects.filter(class_arm=class_arm, active=True).select_related("user").order_by("user__first_name", "user__last_name")
    assessments = DomainAssessment.objects.filter(active=True).order_by("category", "order", "name")

    selected_student_id = request.GET.get("student")
    selected_student = None

    if selected_student_id:
        selected_student = get_object_or_404(Student, pk=selected_student_id, class_arm=class_arm, active=True)

    if request.method == "POST":
        student_id = request.POST.get("student")
        selected_student = get_object_or_404(Student, pk=student_id, class_arm=class_arm, active=True)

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

        messages.success(request, f"Domain assessments saved for {selected_student.full_name}.")
        return redirect("results:domain_assessment", class_arm_id=class_arm.id, term_id=academic_term.id)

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
        "results/domain_assessment.html",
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


# -----------------------------------------------------------------------------
# CLASS TEACHER COMMENTS
# -----------------------------------------------------------------------------


@role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN])
def class_teacher_comment(request, class_arm_id):
    teacher = get_object_or_404(Staff.objects.select_related("user"), user=request.user, active=True)

    class_teacher = get_object_or_404(
        ClassTeacher.objects.select_related("class_arm"),
        teacher=teacher,
        class_arm_id=class_arm_id,
        active=True,
    )

    class_arm = class_teacher.class_arm
    academic_session = get_active_session()

    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("staff:teacher_dashboard")

    selected_term = get_active_term(academic_session)
    if not selected_term:
        messages.error(request, "No active academic term has been set.")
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
                    ClassTeacherComment.objects.filter(
                        student=student,
                        academic_session=academic_session,
                        academic_term=selected_term,
                    ).delete()

        messages.success(request, "Class teacher comments updated successfully.")
        return redirect(request.path)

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

    return render(request, "results/class_teacher_comment.html", context)