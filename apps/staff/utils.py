from datetime import date

from .models import Staff


def generate_staff_id():
    year = date.today().year

    last_staff = (
        Staff.objects.filter(
            staff_id__startswith=f"STF/{year}/"
        )
        .order_by("-staff_id")
        .first()
    )

    if last_staff:
        last_number = int(last_staff.staff_id.split("/")[-1])
        next_number = last_number + 1
    else:
        next_number = 1

    return f"STF/{year}/{next_number:04d}"

def generate_staff_id():
    year = date.today().year

    count = Staff.objects.filter(
        staff_id__startswith=f"STF/{year}/"
    ).count()

    next_number = count + 1

    return f"STF/{year}/{next_number:04d}"