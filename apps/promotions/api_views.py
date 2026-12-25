import json
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import AcademicSession, ClassArm, ClassSubject
from apps.students.models import Student

from .models import (
    CoreSubjectCriterion,
    PromotionCriteria,
    StudentPromotionLog,
    StudentTransferLog,
)
from .utils import evaluate_student_annual_promotion


def _current_session():
    return AcademicSession.objects.filter(is_current=True).first()


def _arm_data(arm):
    return {
        "id": arm.id,
        "name": arm.name,
        "academic_class_id": arm.academic_class_id,
        "academic_class_name": getattr(arm.academic_class, "name", str(arm.academic_class)),
        "label": str(arm),
    }


def _student_name(student):
    return student.full_name or student.user.username


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class CriteriaDashboardAPIView(View):
    def get(self, request):
        session = _current_session()
        arms = list(
            ClassArm.objects.select_related("academic_class").order_by(
                "academic_class__name", "name"
            )
        )
        configured_ids = set(
            PromotionCriteria.objects.filter(academic_session=session).values_list(
                "class_arm_id", flat=True
            )
        ) if session else set()

        return JsonResponse({
            "current_session": {"id": session.id, "name": str(session)} if session else None,
            "class_arms": [
                {**_arm_data(arm), "has_criteria": arm.id in configured_ids}
                for arm in arms
            ],
        })


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class CriteriaDetailAPIView(View):
    def get(self, request, class_arm_id):
        class_arm = get_object_or_404(
            ClassArm.objects.select_related("academic_class"), pk=class_arm_id
        )
        session = _current_session()
        if not session:
            return JsonResponse({"error": "No active academic session found."}, status=400)

        criteria, _ = PromotionCriteria.objects.get_or_create(
            class_arm=class_arm, academic_session=session
        )
        existing_rules = {
            r.subject_id: r.pass_mark
            for r in CoreSubjectCriterion.objects.filter(promotion_criteria=criteria)
        }
        class_subjects = ClassSubject.objects.filter(
            academic_class=class_arm.academic_class, active=True
        ).select_related("subject")

        subjects = [
            {
                "subject_id": cs.subject.id,
                "subject_name": cs.subject.name,
                "is_core": cs.subject.id in existing_rules,
                "pass_mark": str(
                    existing_rules.get(cs.subject.id, criteria.general_subject_pass_mark)
                ),
            }
            for cs in class_subjects
        ]

        return JsonResponse({
            "class_arm": _arm_data(class_arm),
            "session": {"id": session.id, "name": str(session)},
            "criteria": {
                "id": criteria.id,
                "minimum_overall_average": str(criteria.minimum_overall_average),
                "minimum_total_subjects_passed": criteria.minimum_total_subjects_passed,
                "general_subject_pass_mark": str(criteria.general_subject_pass_mark),
            },
            "subjects": subjects,
        })

    def post(self, request, class_arm_id):
        class_arm = get_object_or_404(
            ClassArm.objects.select_related("academic_class"), pk=class_arm_id
        )
        session = _current_session()
        if not session:
            return JsonResponse({"error": "No active academic session found."}, status=400)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON payload."}, status=400)

        try:
            min_avg = Decimal(str(payload.get("minimum_overall_average", "50.00")))
            min_passed = int(payload.get("minimum_total_subjects_passed", 5))
            gen_pass = Decimal(str(payload.get("general_subject_pass_mark", "40.00")))
        except (InvalidOperation, ValueError, TypeError):
            return JsonResponse({"error": "Invalid numeric values in criteria."}, status=400)

        if min_passed < 0:
            return JsonResponse(
                {"error": "Minimum subjects passed cannot be negative."}, status=400
            )

        with transaction.atomic():
            criteria, _ = PromotionCriteria.objects.get_or_create(
                class_arm=class_arm, academic_session=session
            )
            criteria.minimum_overall_average = min_avg
            criteria.minimum_total_subjects_passed = min_passed
            criteria.general_subject_pass_mark = gen_pass
            criteria.save()

            class_subjects = ClassSubject.objects.filter(
                academic_class=class_arm.academic_class, active=True
            )
            valid_subject_ids = {cs.subject_id for cs in class_subjects}

            submitted_map = {
                int(item["subject_id"]): item
                for item in (payload.get("subjects") or [])
                if "subject_id" in item and int(item["subject_id"]) in valid_subject_ids
            }

            for sub_id in valid_subject_ids:
                item = submitted_map.get(sub_id, {})
                if bool(item.get("is_core", False)):
                    try:
                        pass_mark = Decimal(str(item.get("pass_mark", gen_pass)))
                    except (InvalidOperation, ValueError, TypeError):
                        return JsonResponse(
                            {"error": f"Invalid pass mark for subject ID {sub_id}."},
                            status=400,
                        )
                    CoreSubjectCriterion.objects.update_or_create(
                        promotion_criteria=criteria,
                        subject_id=sub_id,
                        defaults={"pass_mark": pass_mark},
                    )
                else:
                    CoreSubjectCriterion.objects.filter(
                        promotion_criteria=criteria, subject_id=sub_id
                    ).delete()

        return JsonResponse({
            "message": f"Promotion criteria saved successfully for {class_arm}!"
        })


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class BulkPromoteAPIView(View):
    def get(self, request, class_arm_id):
        class_arm = get_object_or_404(
            ClassArm.objects.select_related("academic_class"), pk=class_arm_id
        )
        session = _current_session()
        if not session:
            return JsonResponse({"error": "No active academic session found."}, status=400)

        processed_ids = StudentPromotionLog.objects.filter(
            from_session=session, from_class_arm=class_arm
        ).values_list("student_id", flat=True)

        

        students = (
            Student.objects.select_related("user")
            .filter(class_arm=class_arm, active=True)
            .exclude(id__in=processed_ids)
            .order_by("user__last_name", "user__first_name", "id")
        )

        rows = []
        for s in students:
            ev = evaluate_student_annual_promotion(s, session)
            rows.append({
                "id": s.id,
                "admission_number": getattr(s, "admission_number", "") or getattr(s, "student_id", ""),
                "full_name": _student_name(s),
                "evaluation": {
                    "eligible": ev["eligible"],
                    "status": ev["status"],
                    "overall_average": str(ev["overall_average"]),
                    "passed_subjects_count": ev["passed_subjects_count"],
                    "reasons": ev["reasons"],
                },
                "default_action": "PROMOTE" if ev["eligible"] else "REPEAT",
            })
        all_arms = ClassArm.objects.select_related("academic_class").order_by(
            "academic_class__name", "name"
        )
        return JsonResponse({
            "class_arm": _arm_data(class_arm),
            "session": {"id": session.id, "name": str(session)},
            "students": rows,
            "all_class_arms": [_arm_data(a) for a in all_arms],


        })

    def post(self, request, class_arm_id):
        source_arm = get_object_or_404(
            ClassArm.objects.select_related("academic_class"), pk=class_arm_id
        )
        session = _current_session()
        if not session:
            return JsonResponse({"error": "No active academic session found."}, status=400)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON payload."}, status=400)

        entries = payload.get("students") or []
        bulk_target_arm_id = payload.get("bulk_target_class_arm_id")

        if not entries:
            return JsonResponse({"error": "No students were selected."}, status=400)

        promoted_count = 0
        repeated_count = 0

        with transaction.atomic():
            for entry in entries:
                student = get_object_or_404(
                    Student, pk=entry.get("id"), class_arm=source_arm
                )
                action = (entry.get("action") or "PROMOTE").upper()
                target_arm_id = entry.get("target_class_arm_id") or bulk_target_arm_id

                if action == "REPEAT":
                    StudentPromotionLog.objects.create(
                        student=student,
                        from_session=session,
                        from_class_arm=source_arm,
                        to_class_arm=source_arm,
                        status="REPEATED",
                        promoted_by=request.user,
                    )
                    repeated_count += 1

                elif action == "PROMOTE":
                    if not target_arm_id:
                        message = f"Target class arm is required to promote {_student_name(student)}."
                        transaction.set_rollback(True)  # undo the students already moved
                        return JsonResponse({"error": message}, status=400)
                    target_arm = get_object_or_404(
                        ClassArm.objects.select_related("academic_class"), pk=target_arm_id
                    )
                    student.class_arm = target_arm
                    student.academic_class = target_arm.academic_class
                    student.save()

                    StudentPromotionLog.objects.create(
                        student=student,
                        from_session=session,
                        from_class_arm=source_arm,
                        to_class_arm=target_arm,
                        status="PROMOTED",
                        promoted_by=request.user,
                    )
                    promoted_count += 1
                else:
                    transaction.set_rollback(True)
                    return JsonResponse(
                        {"error": f"Unsupported action '{action}'."}, status=400
                    )

        return JsonResponse({
            "message": f"Done! {promoted_count} student(s) promoted and {repeated_count} marked to repeat.",
            "promoted_count": promoted_count,
            "repeated_count": repeated_count,
        })


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class TransferDashboardAPIView(View):
    def get(self, request):
        session = _current_session()
        arms = list(
            ClassArm.objects.select_related("academic_class").order_by(
                "academic_class__name", "name"
            )
        )
        source_arm_id = request.GET.get("source_arm")
        selected_arm = None
        students = []

        if source_arm_id:
            selected_arm = get_object_or_404(ClassArm, pk=source_arm_id)
            
            students_qs = (
                Student.objects.filter(class_arm=selected_arm, active=True)
                .select_related("user", "academic_class", "class_arm")
                .order_by("user__last_name", "user__first_name", "admission_number")
            )

            students_data = [
                {
                    "id": s.id,
                    "admission_number": s.admission_number,
                    "name": s.user.get_full_name() if s.user else str(s),
                    "academic_class_id": s.academic_class_id,
                    "class_arm_id": s.class_arm_id,
                }
                for s in students_qs
            ]

            return JsonResponse({"students": students_data})



        recent_transfers = [
            {
                "id": t.id,
                "student_name": _student_name(t.student),
                "from_arm": str(t.from_class_arm),
                "to_arm": str(t.to_class_arm),
                "reason": t.reason or "",
            }
            for t in StudentTransferLog.objects.select_related(
                "student", "from_class_arm", "to_class_arm", "academic_session"
            ).order_by("-created_at")[:15]
        ]

        return JsonResponse({
            "current_session": {"id": session.id, "name": str(session)} if session else None,
            "class_arms": [_arm_data(a) for a in arms],
            "selected_arm": _arm_data(selected_arm) if selected_arm else None,
            "students": students,
            "recent_transfers": recent_transfers,
        })


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class ProcessTransferAPIView(View):
    def post(self, request):
        session = _current_session()
        if not session:
            return JsonResponse({"error": "No active academic session found."}, status=400)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON payload."}, status=400)

        student_ids = payload.get("student_ids") or []
        target_arm_id = payload.get("target_class_arm")
        reason = (payload.get("transfer_reason") or "").strip()

        if not student_ids:
            return JsonResponse(
                {"error": "Select at least one student to transfer."}, status=400
            )
        if not target_arm_id:
            return JsonResponse(
                {"error": "Select a target class/arm for the transfer."}, status=400
            )

        target_arm = get_object_or_404(
            ClassArm.objects.select_related("academic_class"), pk=target_arm_id
        )
        transferred_count = 0

        with transaction.atomic():
            for sid in student_ids:
                student = get_object_or_404(Student, pk=sid)
                source_arm = student.class_arm
                if source_arm == target_arm:
                    continue

                student.class_arm = target_arm
                student.academic_class = target_arm.academic_class
                student.save()

                StudentTransferLog.objects.create(
                    student=student,
                    academic_session=session,
                    from_class_arm=source_arm,
                    to_class_arm=target_arm,
                    reason=reason,
                    transferred_by=request.user if request.user.is_authenticated else None,
                )
                transferred_count += 1

        return JsonResponse({
            "message": f"Successfully transferred {transferred_count} student(s) to {target_arm}.",
            "transferred_count": transferred_count,
        })