from django.conf import settings
from django.db import models

from core.models import BaseModel


class StaffAttendance(BaseModel):
    """One row per staff member per day. Times come from the server clock, never from the phone."""

    staff = models.ForeignKey("staff.Staff", on_delete=models.CASCADE, related_name="clock_records")
    date = models.DateField()
    clock_in = models.DateTimeField()
    clock_out = models.DateTimeField(null=True, blank=True)
    is_late = models.BooleanField(default=False)
    minutes_late = models.PositiveIntegerField(default=0)
    note = models.CharField(max_length=200, blank=True)
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-date", "staff__staff_id"]
        constraints = [
            models.UniqueConstraint(fields=["staff", "date"], name="one_clock_record_per_staff_per_day"),
        ]

    def __str__(self):
        return f"{self.staff} {self.date}"
