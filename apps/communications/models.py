from django.conf import settings
from django.db import models
from .staff_models import StaffMessage, StaffThread  # noqa: E402,F401


class MessageThread(models.Model):
    class Category(models.TextChoices):
        FEES = "FEES", "Fees & Payments"
        RESULTS = "RESULTS", "Results & Academics"
        GENERAL = "GENERAL", "General Inquiry"
        NOTICE = "NOTICE", "Official School Notice"

    student = models.ForeignKey(
        "students.Student",
        on_delete=models.CASCADE,
        related_name="message_threads",
    )
    subject = models.CharField(max_length=200)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.GENERAL,
    )
    is_closed = models.BooleanField(default=False)
    is_read_by_admin = models.BooleanField(default=False)
    is_read_by_student = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.subject} — {self.student.user.get_full_name()}"


class ThreadMessage(models.Model):
    thread = models.ForeignKey(
        MessageThread,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_thread_messages",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message by {self.sender.get_full_name()} ({self.created_at:%Y-%m-%d %H:%M})"