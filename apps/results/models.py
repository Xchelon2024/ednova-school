from django.db import models
from core.models import BaseModel
from apps.academics.models import AcademicSession, AcademicTerm, ClassSubject


from apps.staff.models import Staff
from apps.staff.models import TeacherSubject
from apps.students.models import StudentSubject, Student


class AssessmentType(BaseModel):

    name = models.CharField(
        max_length=50,
        unique=True,
    )

    score = models.PositiveIntegerField()

    order = models.PositiveSmallIntegerField()

    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class ResultSheet(BaseModel):

    teacher_subject = models.ForeignKey(
        TeacherSubject,
        on_delete=models.CASCADE,
        related_name="result_sheets",
    )

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
    )

    academic_term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
    )

    published = models.BooleanField(default=False)

    class Meta:
        unique_together = (
            "teacher_subject",
            "academic_session",
            "academic_term",
        )

    def __str__(self):
        return (
            f"{self.teacher_subject} "
            f"{self.academic_term}"
        )
    
class Result(BaseModel):

    result_sheet = models.ForeignKey(
        ResultSheet,
        on_delete=models.CASCADE,
        related_name="results",
    )

    student_subject = models.ForeignKey(
        StudentSubject,
        on_delete=models.CASCADE,
    )

    assessment = models.ForeignKey(
        AssessmentType,
        on_delete=models.CASCADE,
    )

    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )

    class Meta:
        unique_together = (
            "result_sheet",
            "student_subject",
            "assessment",
        )



class BehaviourTrait(BaseModel):
    CATEGORY_CHOICES = [
        ("psychomotor", "Psychomotor"),
        ("affective", "Affective Domain"),
    ]

    name = models.CharField(max_length=100)
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
    )
    order = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "order", "name"]

    def __str__(self):
        return self.name


class StudentTraitAssessment(BaseModel):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="trait_assessments",
    )

    trait = models.ForeignKey(
        BehaviourTrait,
        on_delete=models.PROTECT,
        related_name="assessments",
    )

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
    )

    academic_term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
    )

    score = models.PositiveSmallIntegerField(
        choices=[
            (1, "Poor"),
            (2, "Fair"),
            (3, "Good"),
            (4, "Very Good"),
            (5, "Excellent"),
        ]
    )

    class Meta:
        unique_together = (
            "student",
            "trait",
            "academic_session",
            "academic_term",
        )



class DomainAssessment(BaseModel):

    CATEGORY_CHOICES = [
        ("psychomotor", "Psychomotor"),
        ("affective", "Affective Domain"),
    ]

    name = models.CharField(
        max_length=100,
        unique=True,
    )

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
    )

    active = models.BooleanField(
        default=True,
    )

    order = models.PositiveSmallIntegerField(
        default=0,
    )

    class Meta:
        ordering = ["category", "order", "name"]

    def __str__(self):
        return self.name


class StudentDomainAssessment(BaseModel):

    student = models.ForeignKey(
        "students.Student",
        on_delete=models.CASCADE,
        related_name="domain_assessments",
    )

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
    )

    academic_term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
    )

    assessment = models.ForeignKey(
        DomainAssessment,
        on_delete=models.PROTECT,
        related_name="student_assessments",
    )

    rating = models.PositiveSmallIntegerField(
        choices=[
            (1, "1 - Poor"),
            (2, "2 - Fair"),
            (3, "3 - Good"),
            (4, "4 - Very Good"),
            (5, "5 - Excellent"),
        ],
    )

    class Meta:
        unique_together = (
            "student",
            "academic_session",
            "academic_term",
            "assessment",
        )

    def __str__(self):
        return (
            f"{self.student} - "
            f"{self.assessment} - "
            f"{self.rating}"
        )

class ClassTeacherComment(BaseModel):
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.CASCADE,
        related_name="class_teacher_comments",
    )

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
    )

    academic_term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
    )

    teacher = models.ForeignKey(
        "staff.Staff",
        on_delete=models.PROTECT,
    )

    comment = models.TextField(blank=True)

    class Meta:
        unique_together = (
            "student",
            "academic_session",
            "academic_term",
        )

    def __str__(self):
        return f"{self.student} - {self.academic_term}"