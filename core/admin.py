from django.contrib import admin

from .models import School
from .models import SchoolCalendar


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "phone",
        "email",
    )






@admin.register(SchoolCalendar)
class SchoolCalendarAdmin(admin.ModelAdmin):

    list_display = (
        "date",
        "name",
        "event_type",
        "academic_session",
        "is_school_day",
    )

    list_filter = (
        "academic_session",
        "event_type",
        "is_school_day",
    )

    search_fields = (
        "name",
        "description",
    )

    ordering = ("date",)

    date_hierarchy = "date"