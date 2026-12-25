"""Who may see which students. A teacher only sees the arm they are class teacher of."""

from apps.accounts.models import User

from .models import Student


def limited_to_own_class(user):
    return not user.is_superuser and user.role == User.Role.TEACHER


def visible_students(user):
    students = Student.objects.all()
    if limited_to_own_class(user):
        # No class of their own means no students.
        students = students.filter(
            class_arm__class_teacher__teacher__user=user,
            class_arm__class_teacher__teacher__active=True,
            class_arm__class_teacher__active=True,
        )
    return students
