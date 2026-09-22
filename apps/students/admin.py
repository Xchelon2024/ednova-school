from django.contrib import admin

from .models import Student
from .models import Student, StudentSubject


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "registration_number",
        "user",
        "academic_class",
        "class_arm",
        "active",
    )

    search_fields = (
        "registration_number",
        "user__first_name",
        "user__last_name",
    )

    list_filter = (
        "academic_class",
        "class_arm",
        "active",
    )


    
@admin.register(StudentSubject)
class StudentSubjectAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "class_subject",
    )

    list_filter = (
        "class_subject",
    )

    search_fields = (
        "student__registration_number",
        "student__user__first_name",
        "student__user__last_name",
    )