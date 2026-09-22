
from django.db import models
from core.models import BaseModel
from apps.academics.models import AcademicSession, ClassArm, Subject
from apps.students.models import Student


class PromotionCriteria(BaseModel):
    class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.CASCADE,
        related_name="promotion_criteria",
    )
    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.CASCADE,
        related_name="promotion_criteria",
    )
    minimum_overall_average = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=50.00,
        help_text="Minimum annual overall average percentage required to pass.",
    )
    minimum_total_subjects_passed = models.PositiveIntegerField(
        default=5,
        help_text="Minimum total subjects student must pass.",
    )
    general_subject_pass_mark = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=40.00,
        help_text="Default pass mark score for non-core subjects.",
    )

    class Meta:
        unique_together = ("class_arm", "academic_session")
        verbose_name = "Promotion Criteria"
        verbose_name_plural = "Promotion Criteria"

    def __str__(self):
        return f"Criteria for {self.class_arm} ({self.academic_session})"


class CoreSubjectCriterion(BaseModel):
    promotion_criteria = models.ForeignKey(
        PromotionCriteria,
        on_delete=models.CASCADE,
        related_name="core_subjects",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="core_promotion_rules",
    )
    pass_mark = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=50.00,
        help_text="Minimum required annual average score for this specific core subject.",
    )

    class Meta:
        unique_together = ("promotion_criteria", "subject")

    def __str__(self):
        return f"{self.subject.name} Pass Mark ({self.pass_mark}%)"


class StudentPromotionLog(BaseModel):
    PROMOTION_STATUS_CHOICES = [
        ("PROMOTED", "Promoted"),
        ("REPEATED", "Repeated"),
        ("WITHDRAWN", "Withdrawn"),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="promotion_history",
    )
    from_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
        related_name="+",
    )
    from_class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.PROTECT,
        related_name="+",
    )
    to_class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    status = models.CharField(
        max_length=20,
        choices=PROMOTION_STATUS_CHOICES,
        default="PROMOTED",
    )
    promoted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student.full_name} - {self.status}"


class StudentTransferLog(BaseModel):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="transfer_history",
    )
    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
        related_name="transfers",
    )
    from_class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.PROTECT,
        related_name="transfers_from",
    )
    to_class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.PROTECT,
        related_name="transfers_to",
    )
    reason = models.TextField(blank=True, null=True)
    transferred_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Transfer: {self.student.get_full_name()} ({self.from_class_arm} -> {self.to_class_arm})"