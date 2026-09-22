from django.db.models import Max
from django.utils import timezone

from core.models import School
from .models import Student


def generate_registration_number():
    school = School.objects.first()

    if not school:
        raise ValueError("Please create a School first.")

    year = timezone.now().year

    registrations = Student.objects.filter(
        registration_number__startswith=f"{school.code}/{year}/"
    )

    if registrations.exists():
        last = registrations.aggregate(Max("id"))
        student = Student.objects.get(id=last["id__max"])

        number = int(student.registration_number.split("/")[-1]) + 1
    else:
        number = 1

    return f"{school.code}/{year}/{number:05d}"