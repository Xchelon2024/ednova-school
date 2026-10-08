from django.contrib import messages
from django.db import transaction
from django.utils.decorators import method_decorator
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import AcademicSession, ClassArm, ClassSubject
from apps.students.models import Student

from .forms import PromotionCriteriaForm
from .models import (
    CoreSubjectCriterion,
    PromotionCriteria,
    StudentPromotionLog,
    StudentTransferLog,
)
from .utils import evaluate_student_annual_promotion


# =============================================================================
# PROMOTION CRITERIA DASHBOARD & SETTINGS (ADMIN ONLY)
# =============================================================================

@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
def promotion_criteria_dashboard(request):
    """Dashboard to select a Class Arm for setting promotion criteria."""
    current_session = AcademicSession.objects.filter(is_current=True).first()
    class_arms = ClassArm.objects.select_related("academic_class").order_by(
        "academic_class__name", "name"
    )

    context = {
        "class_arms": class_arms,
        "current_session": current_session,
    }
    return render(request, "promotions/criteria_dashboard.html", context)


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class SetPromotionCriteriaView(View):
    def get(self, request, class_arm_id):
        class_arm = get_object_or_404(ClassArm, pk=class_arm_id)
        current_session = AcademicSession.objects.filter(is_current=True).first()

        criteria, _ = PromotionCriteria.objects.get_or_create(
            class_arm=class_arm, academic_session=current_session
        )
        form = PromotionCriteriaForm(instance=criteria)

        class_subjects = ClassSubject.objects.filter(
            academic_class=class_arm.academic_class, active=True
        ).select_related("subject")

        existing_rules = {
            rule.subject_id: rule
            for rule in CoreSubjectCriterion.objects.filter(
                promotion_criteria=criteria
            )
        }

        subject_rows = []
        for cs in class_subjects:
            subject = cs.subject
            existing_rule = existing_rules.get(subject.id)

            subject_rows.append({
                "subject": subject,
                "is_core": True if existing_rule else False,
                "pass_mark": (
                    existing_rule.pass_mark
                    if existing_rule
                    else criteria.general_subject_pass_mark
                ),
            })

        return render(
            request,
            "promotions/set_criteria.html",
            {
                "class_arm": class_arm,
                "session": current_session,
                "form": form,
                "subject_rows": subject_rows,
            },
        )

    def post(self, request, class_arm_id):
        class_arm = get_object_or_404(ClassArm, pk=class_arm_id)
        current_session = AcademicSession.objects.filter(is_current=True).first()
        criteria, _ = PromotionCriteria.objects.get_or_create(
            class_arm=class_arm, academic_session=current_session
        )

        form = PromotionCriteriaForm(request.POST, instance=criteria)

        if form.is_valid():
            saved_criteria = form.save()

            class_subjects = ClassSubject.objects.filter(
                academic_class=class_arm.academic_class, active=True
            )

            with transaction.atomic():
                for cs in class_subjects:
                    subject_id = str(cs.subject.id)
                    is_core = request.POST.get(f"is_core_{subject_id}") == "on"
                    pass_mark = request.POST.get(f"pass_mark_{subject_id}")

                    if is_core:
                        CoreSubjectCriterion.objects.update_or_create(
                            promotion_criteria=saved_criteria,
                            subject=cs.subject,
                            defaults={
                                "pass_mark": pass_mark
                                or saved_criteria.general_subject_pass_mark
                            },
                        )
                    else:
                        CoreSubjectCriterion.objects.filter(
                            promotion_criteria=saved_criteria, subject=cs.subject
                        ).delete()

            messages.success(
                request,
                f"Promotion criteria saved successfully for {class_arm}!",
            )
            return redirect("promotions:set_criteria", class_arm_id=class_arm.id)

        messages.error(request, "Please correct the errors in the form.")
        return redirect("promotions:set_criteria", class_arm_id=class_arm.id)


# =============================================================================
# BULK PROMOTION WORKFLOW (ADMIN ONLY)
# =============================================================================

@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class BulkPromotionView(View):
    def get(self, request, class_arm_id):
        class_arm = get_object_or_404(ClassArm, pk=class_arm_id)
        current_session = AcademicSession.objects.filter(is_current=True).first()

        processed_student_ids = StudentPromotionLog.objects.filter(
            from_session=current_session, from_class_arm=class_arm
        ).values_list("student_id", flat=True)

        students = Student.objects.filter(
            class_arm=class_arm, active=True
        ).exclude(id__in=processed_student_ids)

        student_data = []
        for student in students:
            eval_data = evaluate_student_annual_promotion(student, current_session)
            student_data.append({
                "student": student,
                "evaluation": eval_data,
            })

        all_class_arms = ClassArm.objects.select_related("academic_class").all()

        return render(
            request,
            "promotions/bulk_promote.html",
            {
                "class_arm": class_arm,
                "current_session": current_session,
                "student_data": student_data,
                "all_class_arms": all_class_arms,
            },
        )

    def post(self, request, class_arm_id):
        source_arm = get_object_or_404(ClassArm, pk=class_arm_id)
        current_session = AcademicSession.objects.filter(is_current=True).first()

        selected_student_ids = request.POST.getlist("selected_students")
        bulk_target_arm_id = request.POST.get("bulk_target_class_arm")

        if not selected_student_ids:
            messages.error(request, "No students were selected.")
            return redirect("promotions:bulk_promote", class_arm_id=source_arm.id)

        promoted_count = 0
        repeated_count = 0

        with transaction.atomic():
            for student_id in selected_student_ids:
                student = Student.objects.get(pk=student_id)
                action = request.POST.get(f"action_{student_id}", "PROMOTE")
                target_arm_id = (
                    request.POST.get(f"target_arm_{student_id}")
                    or bulk_target_arm_id
                )

                if action == "REPEAT":
                    StudentPromotionLog.objects.create(
                        student=student,
                        from_session=current_session,
                        from_class_arm=source_arm,
                        to_class_arm=source_arm,
                        status="REPEATED",
                        promoted_by=request.user,
                    )
                    repeated_count += 1

                elif action == "PROMOTE" and target_arm_id:
                    target_arm = ClassArm.objects.select_related(
                        "academic_class"
                    ).get(pk=target_arm_id)

                    student.class_arm = target_arm
                    student.academic_class = target_arm.academic_class
                    student.save()

                    StudentPromotionLog.objects.create(
                        student=student,
                        from_session=current_session,
                        from_class_arm=source_arm,
                        to_class_arm=target_arm,
                        status="PROMOTED",
                        promoted_by=request.user,
                    )
                    promoted_count += 1

        messages.success(
            request,
            f"Done! {promoted_count} student(s) promoted and {repeated_count} marked to repeat.",
        )
        return redirect("promotions:bulk_promote", class_arm_id=source_arm.id)


# =============================================================================
# STUDENT CLASS TRANSFERS (ADMIN ONLY)
# =============================================================================

@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class StudentTransferDashboardView(View):
    def get(self, request):
        current_session = AcademicSession.objects.filter(is_current=True).first()
        class_arms = ClassArm.objects.select_related("academic_class").all()
        selected_arm_id = request.GET.get("source_arm")

        students = []
        selected_arm = None

        if selected_arm_id:
            selected_arm = get_object_or_404(ClassArm, pk=selected_arm_id)
            students = Student.objects.filter(class_arm=selected_arm, active=True)

        recent_transfers = StudentTransferLog.objects.select_related(
            "student", "from_class_arm", "to_class_arm", "academic_session"
        )[:15]

        return render(
            request,
            "promotions/transfer_dashboard.html",
            {
                "class_arms": class_arms,
                "selected_arm": selected_arm,
                "students": students,
                "current_session": current_session,
                "recent_transfers": recent_transfers,
            },
        )


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch"
)
class ProcessStudentTransferView(View):
    def post(self, request):
        current_session = AcademicSession.objects.filter(is_current=True).first()
        student_ids = request.POST.getlist("selected_students")
        target_arm_id = request.POST.get("target_class_arm")
        reason = request.POST.get("transfer_reason", "").strip()

        if not student_ids:
            messages.error(request, "Select at least one student to transfer.")
            return redirect("promotions:dashboard")

        if not target_arm_id:
            messages.error(request, "Select a target class/arm for the transfer.")
            return redirect("promotions:dashboard")

        target_arm = get_object_or_404(ClassArm, pk=target_arm_id)
        transferred_count = 0

        with transaction.atomic():
            for student_id in student_ids:
                student = Student.objects.get(pk=student_id)
                source_arm = student.class_arm

                if source_arm == target_arm:
                    continue

                student.class_arm = target_arm
                student.academic_class = target_arm.academic_class
                student.save()

                StudentTransferLog.objects.create(
                    student=student,
                    academic_session=current_session,
                    from_class_arm=source_arm,
                    to_class_arm=target_arm,
                    reason=reason,
                    transferred_by=request.user if request.user.is_authenticated else None,
                )
                transferred_count += 1

        messages.success(
            request,
            f"Successfully transferred {transferred_count} student(s) to {target_arm}.",
        )
        return redirect("promotions:dashboard")