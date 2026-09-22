from django.contrib import admin


from .models import (
    AcademicSession,
    AcademicTerm,
    AcademicClass,
    ClassArm, Subject, ClassSubject,
)
@admin.register(AcademicSession)
class AcademicSessionAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "start_date",
        "end_date",
        "is_current",
    )


@admin.register(AcademicTerm)
class AcademicTermAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "academic_session",
        "start_date",
        "end_date",
        "is_current",
    )


@admin.register(AcademicClass)
class AcademicClassAdmin(admin.ModelAdmin):
    list_display = ("name",)


@admin.register(ClassArm)
class ClassArmAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "academic_class",
    )

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "category",
    )

    search_fields = (
        "name",
        "code",
    )

    list_filter = (
        "category",
    )

@admin.register(ClassSubject)
class ClassSubjectAdmin(admin.ModelAdmin):

    list_display = (
        "academic_class",
        "subject",
        "is_compulsory",
        "active",
    )

    list_filter = (
        "academic_class",
        "active",
    )

    search_fields = (
        "academic_class__name",
        "subject__name",
    )