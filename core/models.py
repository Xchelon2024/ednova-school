from django.db import models


class BaseModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

        


class School(BaseModel):
    name = models.CharField(max_length=200)

    code = models.CharField(
        max_length=10,
        unique=True,
        help_text="Example: CMC, XSMS",
    )

    motto = models.CharField(max_length=255, blank=True)

    address = models.TextField()

    phone = models.CharField(max_length=20)

    email = models.EmailField(blank=True)

    logo = models.ImageField(
        upload_to="school/logo/",
        blank=True,
        null=True,
    )

    def __str__(self):
        return self.name



class SchoolCalendar(models.Model):

    EVENT_TYPE_CHOICES = [
        ("public_holiday", "Public Holiday"),
        ("school_holiday", "School Holiday"),
        ("mid_term_break", "Mid-Term Break"),
        ("special_closure", "Special Closure"),
        ("special_school_day", "Special School Day"),
    ]

    academic_session = models.ForeignKey(
        "academics.AcademicSession",
        on_delete=models.CASCADE,
        related_name="calendar_events",
    )

    date = models.DateField()

    name = models.CharField(
        max_length=100,
    )

    event_type = models.CharField(
        max_length=30,
        choices=EVENT_TYPE_CHOICES,
    )

    is_school_day = models.BooleanField(
        default=False,
        help_text=(
            "Enable this for exceptional days when school "
            "should operate despite the normal calendar."
        ),
    )

    description = models.TextField(
        blank=True,
    )

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["academic_session", "date"],
                name="unique_school_calendar_date_per_session",
            )
        ]
        verbose_name = "School Calendar Event"
        verbose_name_plural = "School Calendar Events"

    def __str__(self):
        return f"{self.date} - {self.name}"