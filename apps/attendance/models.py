

from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    ClassArm,
)
from django.db import models
from apps.academics.models import AcademicSession, AcademicTerm
from apps.students.models import Student


class AttendanceRecord(models.Model):
    STATUS_CHOICES = [
        ("present", "Present"),
        ("absent", "Absent"),
        ("late", "Late"),
        ("excused", "Excused"),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    academic_term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="present",
    )
    remark = models.CharField(
        max_length=255,
        blank=True,
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["student__registration_number"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "student",
                    "academic_session",
                    "academic_term",
                    "date",
                ],
                name="unique_student_attendance_per_day",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.date} - {self.get_status_display()}"