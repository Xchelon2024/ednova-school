from django.contrib import admin

from .models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "published",
        "publish_date",
        "expires_at",
    )

    list_filter = (
        "published",
        "publish_date",
    )

    search_fields = (
        "title",
        "message",
    )

    ordering = (
        "-publish_date",
    )