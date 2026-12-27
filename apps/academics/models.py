from django.conf import settings
from django.db import models
from core.models import BaseModel
from core.choices import SubjectCategory


class AcademicSession(BaseModel):
    name = models.CharField(max_length=20, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date"]
        verbose_name = "Academic Session"
        verbose_name_plural = "Academic Sessions"

    def __str__(self):
        return self.name
    def save(self, *args, **kwargs):
        if self.is_current:
            AcademicSession.objects.exclude( pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)
    


class AcademicTerm(BaseModel):
    TERM_CHOICES = [
        ("First", "First Term"),
        ("Second", "Second Term"),
        ("Third", "Third Term"),
    ]

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.CASCADE,
        related_name="terms",
    )

    name = models.CharField(max_length=10, choices=TERM_CHOICES)

    start_date = models.DateField()
    end_date = models.DateField()

    is_current = models.BooleanField(default=False)

    class Meta:
        unique_together = ("academic_session", "name")
        ordering = ["academic_session", "start_date"]

    def __str__(self):
        return f"{self.name} - {self.academic_session}"

    def save(self, *args, **kwargs):
        if self.is_current:
            AcademicTerm.objects.filter(academic_session=self.academic_session).exclude( pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)


class AcademicClass(BaseModel):
    name = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Academic Class"
        verbose_name_plural = "Academic Classes"

    def __str__(self):
        return self.name


class ClassArm(BaseModel):
    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        related_name="arms",
    )

    name = models.CharField(max_length=20)

    class Meta:
        ordering = ["academic_class", "name"]
        unique_together = ("academic_class", "name")
        verbose_name = "Class Arm"
        verbose_name_plural = "Class Arms"

    def __str__(self):
        return f"{self.academic_class} {self.name}"

class Subject(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)

    category = models.CharField(
        max_length=20,
        choices=SubjectCategory.choices,
        default=SubjectCategory.CORE,
    )

    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ClassSubject(BaseModel):

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        related_name="class_subjects",
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="class_subjects",
    )

    is_compulsory = models.BooleanField(default=True)

    active = models.BooleanField(default=True)

    class Meta:
        unique_together = (
            "academic_class",
            "subject",
        )

        ordering = (
            "academic_class",
            "subject",
        )

    def __str__(self):
        return f"{self.academic_class} - {self.subject}"


class SchemeOfWork(BaseModel):
    """One scheme per class, subject and term. All arms of a class share it."""

    term = models.ForeignKey(AcademicTerm, on_delete=models.CASCADE, related_name="schemes")
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE, related_name="schemes")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="schemes")
    recommended_books = models.TextField(blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        unique_together = ("term", "academic_class", "subject")

    def __str__(self):
        return f"{self.academic_class} {self.subject} ({self.term})"


class SchemeWeek(models.Model):
    scheme = models.ForeignKey(SchemeOfWork, on_delete=models.CASCADE, related_name="weeks")
    number = models.PositiveSmallIntegerField()
    topic = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    objectives = models.TextField(blank=True)

    class Meta:
        ordering = ["number"]
        unique_together = ("scheme", "number")

    def __str__(self):
        return f"Week {self.number}: {self.topic}"
