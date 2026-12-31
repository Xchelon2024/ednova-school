import json
from collections import Counter
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.academics.models import AcademicSession, AcademicTerm, ClassArm, ClassSubject
from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.finance.services import can_access_results
from apps.reports.services import build_report_card
from apps.staff.models import ClassTeacher, Staff, TeacherSubject
from apps.students.models import Student, StudentSubject

from . import excel_import
from .models import (
    AssessmentType,
    ClassTeacherComment,
    DomainAssessment,
    Result,
    ResultSheet,
    StudentDomainAssessment,
)
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .report_utils import get_domain_ratings
from .views import get_active_session, get_active_term


def _student_name(student):
    user = getattr(student, "user", None)
    if user:
        full = user.get_full_name().strip()
        return full or user.username or str(student)
    return str(student)


def _grade_for_total(total):
    if total >= 70:
        return "A"
    if total >= 60:
        return "B"
    if total >= 50:
        return "C"
    if total >= 45:
        return "D"
    if total >= 40:
        return "E"
    return "F"


def _sync_student_subjects(assignment):
    class_subject = ClassSubject.objects.filter(
        academic_class=assignment.academic_class,
        subject=assignment.subject,
    ).first()
    if not class_subject:
        return

    active_students = list(
        Student.objects.filter(
            academic_class=assignment.academic_class,
            class_arm=assignment.class_arm,
            active=True,
        )
    )
    existing_ids = set(
        StudentSubject.objects.filter(
            class_subject=class_subject,
            student__in=active_students,
        ).values_list("student_id", flat=True)
    )
    missing = [
        StudentSubject(student=st, class_subject=class_subject)
        for st in active_students
        if st.id not in existing_ids
    ]
    if missing:
        StudentSubject.objects.bulk_create(missing)


def _serialize_sheet_summary(sheet):
    ts = sheet.teacher_subject
    teacher_user = getattr(ts.teacher, "user", None)
    teacher_name = (
        teacher_user.get_full_name().strip() or teacher_user.username
        if teacher_user
        else str(ts.teacher)
    )
    return {
        "id": sheet.id,
        "assignment_id": ts.id,
        "class_name": str(ts.academic_class),
        "arm_name": str(ts.class_arm),
        "subject_name": str(ts.subject),
        "teacher_name": teacher_name,
        "term_id": sheet.academic_term_id,
        "term_name": sheet.academic_term.name,
        "published": sheet.published,
    }


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER, User.Role.STUDENT]),
    name="dispatch",
)
class ResultsOverviewAPIView(View):
    def get(self, request):
        session = get_active_session()
        if not session:
            return JsonResponse({"error": "No active academic session has been set."}, status=400)

        terms = list(
            AcademicTerm.objects.filter(academic_session=session).order_by("start_date")
        )
        term_id = request.GET.get("term")
        if term_id:
            selected_term = get_object_or_404(AcademicTerm, pk=term_id, academic_session=session)
        else:
            selected_term = get_active_term(session)

        if not selected_term:
            return JsonResponse({"error": "No academic term is configured for this session."}, status=400)

        role = request.user.role
        is_admin = role in (User.Role.ADMIN, User.Role.SUPER_ADMIN)
        is_teacher = role == User.Role.TEACHER
        is_student = role == User.Role.STUDENT

        payload = {
            "role": role,
            "is_admin": is_admin,
            "is_teacher": is_teacher,
            "is_student": is_student,
            "session": {"id": session.id, "name": str(session)},
            "terms": [{"id": t.id, "name": t.name} for t in terms],
            "selected_term": {"id": selected_term.id, "name": selected_term.name},
        }

        if is_admin:
            sheets = (
                ResultSheet.objects.filter(
                    academic_session=session,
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
                    "teacher_subject__academic_class__name",
                    "teacher_subject__class_arm__name",
                    "teacher_subject__subject__name",
                )
            )
            payload["result_sheets"] = [_serialize_sheet_summary(s) for s in sheets]

        if is_teacher:
            staff = Staff.objects.filter(user=request.user, active=True).first()
            assignments = []
            class_arms = []
            if staff:
                ts_qs = (
                    TeacherSubject.objects.filter(teacher=staff, active=True)
                    .select_related("academic_class", "class_arm", "subject")
                    .order_by("academic_class__name", "class_arm__name", "subject__name")
                )
                existing_sheets = {
                    s.teacher_subject_id: s
                    for s in ResultSheet.objects.filter(
                        teacher_subject__in=ts_qs,
                        academic_session=session,
                        academic_term=selected_term,
                    )
                }
                for ts in ts_qs:
                    sheet = existing_sheets.get(ts.id)
                    assignments.append({
                        "id": ts.id,
                        "class_name": str(ts.academic_class),
                        "arm_name": str(ts.class_arm),
                        "subject_name": str(ts.subject),
                        "sheet_id": sheet.id if sheet else None,
                        "published": sheet.published if sheet else False,
                    })

                ct_qs = ClassTeacher.objects.filter(
                    teacher=staff, active=True
                ).select_related("class_arm__academic_class")
                class_arms = [
                    {
                        "id": ct.class_arm.id,
                        "label": f"{ct.class_arm.academic_class.name} {ct.class_arm.name}".strip(),
                    }
                    for ct in ct_qs
                ]

            payload["assignments"] = assignments
            payload["class_arms"] = class_arms

        if is_student:
            student = get_object_or_404(
                Student.objects.select_related("user", "academic_class", "class_arm"),
                user=request.user,
            )
            # Same calculation as the printed report card, so the numbers always agree.
            allowed = can_access_results(student)
            published_rows, summary = [], None
            if allowed:
                card, data = build_report_card(student, session, selected_term)
                published_rows = [
                    {
                        "subject": r["subject"].name,
                        "scores": [
                            {
                                "name": c["assessment"].name,
                                "max": c["assessment"].score,
                                "value": None if c["score"] == "-" else float(c["score"]),
                            }
                            for c in r["cells"]
                        ],
                        "total": float(r["total"]),
                        "grade": r["grade"],
                        "remark": r["remark"],
                        "position": r["position"],
                    }
                    for r in card["report_rows"]
                ]
                if published_rows:
                    summary = {
                        "average": card["overall_average"],
                        "grade": card["overall_grade"],
                        "position": card["position_label"],
                        "class_size": data["class_population"],
                    }

            comment_obj = ClassTeacherComment.objects.filter(
                student=student,
                academic_session=session,
                academic_term=selected_term,
            ).first()
            domains = get_domain_ratings([student], session, selected_term).get(
                student.id, {"affective": [], "psychomotor": []}
            )

            payload["student_report"] = {
                "student_name": _student_name(student),
                "registration_number": getattr(student, "registration_number", "") or "",
                "class_label": f"{student.academic_class} {student.class_arm}".strip(),
                "rows": published_rows,
                "summary": summary,
                "restricted": not allowed,
                "teacher_comment": comment_obj.comment if comment_obj and allowed else "",
                "domains": domains if allowed else {"affective": [], "psychomotor": []},
            }

        return JsonResponse(payload)


@method_decorator(
    role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class OpenResultSheetAPIView(View):
    def post(self, request, assignment_id):
        assignment = get_object_or_404(
            TeacherSubject.objects.select_related(
                "academic_class", "class_arm", "subject", "teacher"
            ),
            pk=assignment_id,
            active=True,
        )
        if request.user.role == User.Role.TEACHER and assignment.teacher.user_id != request.user.id:
            return JsonResponse({"error": "You are not assigned to this subject."}, status=403)

        session = get_active_session()
        if not session:
            return JsonResponse({"error": "No active academic session has been set."}, status=400)

        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            data = {}

        term_id = data.get("term_id") or request.GET.get("term")
        if term_id:
            term = get_object_or_404(AcademicTerm, pk=term_id, academic_session=session)
        else:
            term = get_active_term(session)

        if not term:
            return JsonResponse({"error": "No academic term configured."}, status=400)

        sheet, _ = ResultSheet.objects.get_or_create(
            teacher_subject=assignment,
            academic_session=session,
            academic_term=term,
            defaults={"published": False},
        )
        _sync_student_subjects(assignment)

        return JsonResponse({"sheet_id": sheet.id})


@method_decorator(
    role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)





@method_decorator(
    role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class ResultSheetDetailAPIView(View):
    def _get_sheet_and_check(self, request, result_sheet_id):
        sheet = get_object_or_404(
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
        if (
            request.user.role == User.Role.TEACHER
            and sheet.teacher_subject.teacher.user_id != request.user.id
        ):
            return None, JsonResponse({"error": "Permission denied for this sheet."}, status=403)
        return sheet, None

    def _get_assessments(self):
        assessments = list(AssessmentType.objects.filter(active=True).order_by("order", "id"))
        if not assessments:
            assessments = list(AssessmentType.objects.all().order_by("order", "id"))
        return assessments

    def get(self, request, result_sheet_id):
        sheet, err = self._get_sheet_and_check(request, result_sheet_id)
        if err:
            return err

        _sync_student_subjects(sheet.teacher_subject)
        assessments = self._get_assessments()

        student_subjects = (
            StudentSubject.objects.filter(
                class_subject__academic_class=sheet.teacher_subject.academic_class,
                student__class_arm=sheet.teacher_subject.class_arm,
                class_subject__subject=sheet.teacher_subject.subject,
                student__active=True,
            )
            .select_related("student__user")
            .order_by("student__registration_number", "student__user__first_name")
        )

        score_map = {
            (r.student_subject_id, r.assessment_id): float(r.score)
            for r in Result.objects.filter(result_sheet=sheet)
        }

        rows = []
        grade_counts = Counter({"A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "F": 0})

        for ss in student_subjects:
            scores = {}
            total = 0.0
            for asm in assessments:
                val = score_map.get((ss.id, asm.id))
                scores[str(asm.id)] = val if val is not None else ""
                if val is not None:
                    total += val
            grade = _grade_for_total(total)
            grade_counts[grade] += 1
            rows.append({
                "student_subject_id": ss.id,
                "student_id": ss.student_id,
                "student_name": _student_name(ss.student),
                "registration_number": getattr(ss.student, "registration_number", "") or "",
                "scores": scores,
                "total": round(total, 2),
                "grade": grade,
            })

        is_admin = request.user.role in (User.Role.ADMIN, User.Role.SUPER_ADMIN)
        is_assigned_teacher = (
            request.user.role == User.Role.TEACHER
            and sheet.teacher_subject.teacher.user_id == request.user.id
        )

        return JsonResponse({
            "sheet": _serialize_sheet_summary(sheet),
            "published": bool(sheet.published),
            "can_edit": (not sheet.published) and (is_admin or is_assigned_teacher),
            "export_url": f"/results/sheet/{sheet.id}/export-excel/",
            "assessments": [
                {"id": a.id, "name": a.name, "score": float(a.score), "order": a.order}
                for a in assessments
            ],
            "rows": rows,
            "grade_counts": dict(grade_counts),
        })

    def post(self, request, result_sheet_id):
        sheet, err = self._get_sheet_and_check(request, result_sheet_id)
        if err:
            return err

        if sheet.published:
            return JsonResponse(
                {"error": "This result sheet is published and cannot be edited."},
                status=400,
            )

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        entries = payload.get("rows") or []
        assessments = {a.id: a for a in self._get_assessments()}
        valid_ss_ids = set(
            StudentSubject.objects.filter(
                class_subject__academic_class=sheet.teacher_subject.academic_class,
                student__class_arm=sheet.teacher_subject.class_arm,
                class_subject__subject=sheet.teacher_subject.subject,
            ).values_list("id", flat=True)
        )

        # Pass 1: check every score first. Nothing is written if anything is wrong.
        errors = []
        to_clear = []
        to_save = []
        for row in entries:
            ss_id = row.get("student_subject_id")
            if ss_id not in valid_ss_ids:
                continue
            for asm_id_str, raw_val in (row.get("scores") or {}).items():
                try:
                    asm = assessments.get(int(asm_id_str))
                except (TypeError, ValueError):
                    continue
                if not asm:
                    continue

                if raw_val in ("", None):
                    to_clear.append((ss_id, asm))
                    continue

                try:
                    score = Decimal(str(raw_val).strip())
                except (InvalidOperation, ValueError):
                    errors.append(f"{asm.name}: '{raw_val}' is not a number.")
                    continue
                if not score.is_finite():
                    errors.append(f"{asm.name}: '{raw_val}' is not a valid score.")
                    continue

                max_score = Decimal(str(asm.score))
                if score < Decimal("0") or score > max_score:
                    errors.append(
                        f"{asm.name}: {score} must be between 0 and {max_score}."
                    )
                    continue

                to_save.append(
                    (ss_id, asm, score.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                )

        if errors:
            return JsonResponse(
                {
                    "error": f"Not saved. {len(errors)} score(s) rejected. {errors[0]}",
                    "errors": errors[:20],
                },
                status=400,
            )

        # Pass 2: write everything in one transaction.
        with transaction.atomic():
            for ss_id, asm in to_clear:
                Result.objects.filter(
                    result_sheet=sheet,
                    student_subject_id=ss_id,
                    assessment=asm,
                ).delete()
            for ss_id, asm, score in to_save:
                Result.objects.update_or_create(
                    result_sheet=sheet,
                    student_subject_id=ss_id,
                    assessment=asm,
                    defaults={"score": score},
                )

        return JsonResponse({"message": "Result sheet saved successfully."})

@method_decorator(
    role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class ResultSheetImportAPIView(ResultSheetDetailAPIView):
    """Reads an uploaded score sheet. The teacher checks the scores, then saves as usual."""

    http_method_names = ["post"]

    def post(self, request, result_sheet_id):
        sheet, err = self._get_sheet_and_check(request, result_sheet_id)
        if err:
            return err
        if sheet.published:
            return JsonResponse({"error": "This result sheet is published and cannot be edited."}, status=400)

        uploaded = request.FILES.get("file")
        if not uploaded:
            return JsonResponse({"error": "Choose a file to upload."}, status=400)

        _sync_student_subjects(sheet.teacher_subject)
        students = {
            ss.student.registration_number: (ss.id, _student_name(ss.student))
            for ss in StudentSubject.objects.filter(
                class_subject__academic_class=sheet.teacher_subject.academic_class,
                student__class_arm=sheet.teacher_subject.class_arm,
                class_subject__subject=sheet.teacher_subject.subject,
                student__active=True,
            ).select_related("student__user")
        }
        try:
            rows, problems = excel_import.read_scores(uploaded, sheet, self._get_assessments(), students)
        except excel_import.SheetError as e:
            return JsonResponse({"error": str(e)}, status=400)

        return JsonResponse({"rows": rows, "problems": problems})


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class TogglePublishAPIView(View):
    def post(self, request, result_sheet_id):
        sheet = get_object_or_404(ResultSheet, pk=result_sheet_id)
        sheet.published = not sheet.published
        sheet.save(update_fields=["published"])
        state = "published" if sheet.published else "unpublished"
        return JsonResponse({
            "message": f"Result sheet {state} successfully.",
            "published": sheet.published,
        })



@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class BulkPublishAPIView(View):
    def post(self, request):
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        sheet_ids = data.get("sheet_ids") or []
        action = data.get("action", "publish")
        if not sheet_ids:
            return JsonResponse({"error": "Select at least one result sheet."}, status=400)

        publish_state = action == "publish"
        updated = ResultSheet.objects.filter(id__in=sheet_ids).update(published=publish_state)
        return JsonResponse({
            "message": f"{updated} result sheet(s) {'published' if publish_state else 'unpublished'}."
        })


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class DomainAssessmentListAPIView(View):
    def get(self, request):
        items = DomainAssessment.objects.order_by("category", "order", "name")
        return JsonResponse({
            "domains": [
                {
                    "id": d.id,
                    "name": d.name,
                    "category": d.category,
                    "category_label": d.get_category_display(),
                    "order": d.order,
                    "active": d.active,
                }
                for d in items
            ]
        })

    def post(self, request):
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        name = (data.get("name") or "").strip()
        category = data.get("category", "affective")
        if not name:
            return JsonResponse({"error": "Name is required."}, status=400)
        if category not in ("affective", "psychomotor"):
            return JsonResponse({"error": "Invalid category."}, status=400)

        domain = DomainAssessment.objects.create(
            name=name,
            category=category,
            order=int(data.get("order") or 0),
            active=bool(data.get("active", True)),
        )
        return JsonResponse({"message": "Assessment domain created.", "id": domain.id}, status=201)


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class DomainAssessmentUpdateAPIView(View):
    def post(self, request, pk):
        domain = get_object_or_404(DomainAssessment, pk=pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        if "name" in data and str(data["name"]).strip():
            domain.name = str(data["name"]).strip()
        if data.get("category") in ("affective", "psychomotor"):
            domain.category = data["category"]
        if "order" in data:
            domain.order = int(data["order"] or 0)
        if "active" in data:
            domain.active = bool(data["active"])
        domain.save()
        return JsonResponse({"message": "Assessment domain updated."})


@method_decorator(
    role_required([User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class ClassTeacherAssessmentAPIView(View):
    def _verify_access(self, request, class_arm_id):
        class_arm = get_object_or_404(ClassArm.objects.select_related("academic_class"), pk=class_arm_id)
        if request.user.role == User.Role.TEACHER:
            staff = get_object_or_404(Staff, user=request.user, active=True)
            get_object_or_404(ClassTeacher, teacher=staff, class_arm=class_arm, active=True)
        else:
            staff = Staff.objects.filter(user=request.user, active=True).first()
        return class_arm, staff

    def get(self, request, class_arm_id):
        class_arm, _ = self._verify_access(request, class_arm_id)
        session = get_active_session()
        if not session:
            return JsonResponse({"error": "No active session."}, status=400)

        term_id = request.GET.get("term")
        term = (
            get_object_or_404(AcademicTerm, pk=term_id, academic_session=session)
            if term_id
            else get_active_term(session)
        )

        students = list(
            Student.objects.filter(class_arm=class_arm, active=True)
            .select_related("user")
            .order_by("registration_number", "user__first_name")
        )
        domains = list(DomainAssessment.objects.filter(active=True).order_by("category", "order", "name"))

        ratings = {
            (r.student_id, r.assessment_id): r.rating
            for r in StudentDomainAssessment.objects.filter(
                student__in=students,
                academic_session=session,
                academic_term=term,
            )
        }
        comments = {
            c.student_id: c.comment
            for c in ClassTeacherComment.objects.filter(
                student__in=students,
                academic_session=session,
                academic_term=term,
            )
        }

        return JsonResponse({
            "class_arm": {
                "id": class_arm.id,
                "label": f"{class_arm.academic_class.name} {class_arm.name}".strip(),
            },
            "term": {"id": term.id, "name": term.name},
            "domains": [
                {
                    "id": d.id,
                    "name": d.name,
                    "category": d.category,
                    "category_label": d.get_category_display(),
                }
                for d in domains
            ],
            "students": [
                {
                    "id": st.id,
                    "name": _student_name(st),
                    "registration_number": getattr(st, "registration_number", "") or "",
                    "ratings": {
                        str(d.id): ratings.get((st.id, d.id), "")
                        for d in domains
                    },
                    "comment": comments.get(st.id, ""),
                }
                for st in students
            ],
        })

    def post(self, request, class_arm_id):
        class_arm, staff = self._verify_access(request, class_arm_id)
        session = get_active_session()
        if not session:
            return JsonResponse({"error": "No active session."}, status=400)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        term_id = payload.get("term_id")
        term = (
            get_object_or_404(AcademicTerm, pk=term_id, academic_session=session)
            if term_id
            else get_active_term(session)
        )

        valid_students = {
            st.id: st for st in Student.objects.filter(class_arm=class_arm, active=True)
        }
        valid_domain_ids = set(
            DomainAssessment.objects.filter(active=True).values_list("id", flat=True)
        )

        with transaction.atomic():
            for entry in payload.get("students") or []:
                st_id = entry.get("id")
                student = valid_students.get(st_id)
                if not student:
                    continue

                for dom_id_str, raw_rating in (entry.get("ratings") or {}).items():
                    try:
                        dom_id = int(dom_id_str)
                    except (TypeError, ValueError):
                        continue
                    if dom_id not in valid_domain_ids:
                        continue
                    if raw_rating in ("", None):
                        StudentDomainAssessment.objects.filter(
                            student=student,
                            academic_session=session,
                            academic_term=term,
                            assessment_id=dom_id,
                        ).delete()
                        continue
                    try:
                        rating = max(1, min(5, int(raw_rating)))
                    except (TypeError, ValueError):
                        continue
                    StudentDomainAssessment.objects.update_or_create(
                        student=student,
                        academic_session=session,
                        academic_term=term,
                        assessment_id=dom_id,
                        defaults={"rating": rating},
                    )

                comment_text = (entry.get("comment") or "").strip()
                if comment_text and staff:
                    ClassTeacherComment.objects.update_or_create(
                        student=student,
                        academic_session=session,
                        academic_term=term,
                        defaults={"teacher": staff, "comment": comment_text},
                    )
                elif not comment_text:
                    ClassTeacherComment.objects.filter(
                        student=student,
                        academic_session=session,
                        academic_term=term,
                    ).delete()

        return JsonResponse({"message": "Domain ratings and comments saved successfully."})