from django.contrib import admin

from .models import Department, Staff, TeacherSubject, ClassTeacher

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name",)


@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    list_display = (
        "staff_id",
        "user",
        "department",
        "designation",
        "active",
    )

    list_filter = (
        "department",
        "active",
    )

    search_fields = (
        "staff_id",
        "user__first_name",
        "user__last_name",
        "user__email",
    )

@admin.register(TeacherSubject)
class TeacherSubjectAdmin(admin.ModelAdmin):

    list_display = (
        "teacher",
        "academic_class",
        "class_arm",
        "subject",
        "active",
    )

    list_filter = (
        "academic_class",
        "class_arm",
        "subject",
        "active",
    )

    search_fields = (
        "teacher__user__first_name",
        "teacher__user__last_name",
        "subject__name",
    )

@admin.register(ClassTeacher)
class ClassTeacherAdmin(admin.ModelAdmin):

    list_display = (
        "teacher",
        "class_arm",
        "active",
    )

    search_fields = (
        "teacher__user__first_name",
        "teacher__user__last_name",
        "teacher__staff_id",
    )

    list_filter = (
        "active",
    )