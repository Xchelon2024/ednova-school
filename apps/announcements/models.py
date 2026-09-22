from django.db import models

from core.models import BaseModel


class Announcement(BaseModel):

    title = models.CharField(
        max_length=200,
    )

    message = models.TextField()

    published = models.BooleanField(
        default=True,
    )

    publish_date = models.DateTimeField(
        auto_now_add=True,
    )

    expires_at = models.DateTimeField(
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-publish_date"]

    def __str__(self):
        return self.title