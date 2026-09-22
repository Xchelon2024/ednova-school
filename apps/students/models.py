from django.db import models

from core.models import BaseModel
from apps.academics.models import ClassSubject
from apps.accounts.models import User
from apps.academics.models import (
    AcademicSession,
    AcademicClass,
    ClassArm,
    Subject,
)


from core.choices import (
    GenderChoices,
    GuardianRelationshipChoices,
    BloodGroupChoices,
    GenotypeChoices,
    ReligionChoices,
)

class Student(BaseModel):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )

    registration_number = models.CharField(
        max_length=30,
        unique=True,
    )

    admission_number = models.CharField(
        max_length=30,
        blank=True,
    )

    admission_date = models.DateField()

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
    )

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.PROTECT,
    )

    class_arm = models.ForeignKey(
        ClassArm,
        on_delete=models.PROTECT,
    )

    date_of_birth = models.DateField()

    gender = models.CharField(
        max_length=10,
        choices=GenderChoices.choices,
    )

    passport = models.ImageField(
        upload_to="students/passports/",
        blank=True,
        null=True,
    )

    address = models.TextField()

    state_of_origin = models.CharField(
        max_length=100,
        blank=True,
    )

    local_government = models.CharField(
        max_length=100,
        blank=True,
    )

    blood_group = models.CharField(
    max_length=3,
    choices=BloodGroupChoices.choices,
    blank=True,
    )

    genotype = models.CharField(
    max_length=10,
    choices=GenotypeChoices.choices,
    blank=True,
    )

    religion = models.CharField(
    max_length=20,
    choices=ReligionChoices.choices,
    blank=True,
    )

    guardian_name = models.CharField(
        max_length=150,
    )

    guardian_phone = models.CharField(
        max_length=20,
    )

    guardian_email = models.EmailField(
        blank=True,
    )

    guardian_address = models.TextField(
        blank=True,
    )

    guardian_relationship = models.CharField(
    max_length=20,
    choices=GuardianRelationshipChoices.choices,)

    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["registration_number"]

    @property
    def full_name(self):
        return self.user.get_full_name()

    def __str__(self):
        return f"{self.registration_number} - {self.full_name}"

    def save(self, *args, **kwargs):
        # Automatically keep academic_class synced with class_arm
        if self.class_arm and self.class_arm.academic_class:
            self.academic_class = self.class_arm.academic_class
        super().save(*args, **kwargs)
    



class StudentSubject(BaseModel):

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="subjects",
    )

    class_subject = models.ForeignKey(
        ClassSubject,
        on_delete=models.CASCADE,
        related_name="students",
    )

    class Meta:
        unique_together = (
            "student",
            "class_subject",
        )

    def __str__(self):
        return f"{self.student} - {self.class_subject}"

