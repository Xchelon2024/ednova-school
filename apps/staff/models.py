from django.db import models
from core.models import BaseModel
from apps.accounts.models import User
from core.choices import GenderChoices
from apps.academics.models import (
    ClassSubject,
    ClassArm,
)
from apps.academics.models import (
    AcademicClass,
    ClassArm,
    Subject,
    ClassSubject,
)
 

class Department(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
    

class Staff(BaseModel):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="staff_profile",
    )

    staff_id = models.CharField(
        max_length=30,
        unique=True,
    )

    employment_date = models.DateField()

    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    designation = models.CharField(
    max_length=100,
    blank=True,)

    qualification = models.CharField(
        max_length=150,
        blank=True,
    )

    gender = models.CharField(
        max_length=10,
        choices=GenderChoices.choices,
    )

    phone = models.CharField(max_length=20)

    address = models.TextField()

    passport = models.ImageField(
        upload_to="staff/passports/",
        blank=True,
        null=True,
    )

    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["staff_id"]
    
    @property
    def full_name(self):
        return self.user.get_full_name()

    def __str__(self):
        return f"{self.staff_id} - {self.user.get_full_name()}"
    

class TeacherSubject(BaseModel):

    teacher = models.ForeignKey(
        Staff,
        on_delete=models.CASCADE,
        related_name="subject_assignments",
    )

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        related_name="teacher_subjects",
    )

    class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.CASCADE,
        related_name="teacher_subjects",
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="teacher_subjects",
    )

    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "academic_class",
                    "class_arm",
                    "subject",
                ],
                name="unique_class_arm_subject_teacher",
            ),
        ]

        ordering = (
            "academic_class",
            "class_arm",
            "subject",
        )

    def __str__(self):
        return (
            f"{self.teacher.user.get_full_name()} | "
            f"{self.academic_class} "
            f"{self.class_arm.name} | "
            f"{self.subject}"
        )

    
class ClassTeacher(BaseModel):

    teacher = models.OneToOneField(
        Staff,
        on_delete=models.CASCADE,
        related_name="class_teacher_assignment",
    )

    class_arm = models.OneToOneField(
        ClassArm,
        on_delete=models.CASCADE,
        related_name="class_teacher",
    )

    active = models.BooleanField(
        default=True,
    )

    def __str__(self):
        return f"{self.class_arm} - {self.teacher.full_name}"