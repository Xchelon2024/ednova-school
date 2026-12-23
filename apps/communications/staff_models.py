from django.conf import settings
from django.db import models


class StaffThread(models.Model):
    """A conversation between the school office (admin, super admin, vice principal) and ONE teacher.

    A notice to many teachers is stored as one thread per teacher, all sharing a `broadcast_id`,
    so each teacher has their own read/unread state and can reply privately.
    """

    class Category(models.TextChoices):
        GENERAL = "GENERAL", "General"
        NOTICE = "NOTICE", "Official notice"
        ACADEMIC = "ACADEMIC", "Academics & results"
        DUTY = "DUTY", "Duty & timetable"

    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_threads")
    subject = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.GENERAL)
    is_closed = models.BooleanField(default=False)
    is_read_by_admin = models.BooleanField(default=True)
    is_read_by_teacher = models.BooleanField(default=False)
    broadcast_id = models.CharField(max_length=36, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.subject} - {self.teacher}"


class StaffMessage(models.Model):
    thread = models.ForeignKey(StaffThread, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_staff_messages")
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
