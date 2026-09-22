from django.contrib import admin

from .models import AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "academic_session",
        "academic_term",
        "date",
        "status",
    )

    list_filter = (
        "academic_session",
        "academic_term",
        "date",
        "status",
    )

    search_fields = (
        "student__registration_number",
        "student__user__first_name",
        "student__user__last_name",
    )

    ordering = (
        "-date",
        "student__registration_number",
    )