from django.db import transaction

from apps.accounts.models import User
from django.db import transaction
from .models import (
    TeacherSubject,
    ClassTeacher,
)
from .models import Staff
from .utils import generate_staff_id


class StaffAdmissionService:

    @staticmethod
    @transaction.atomic
    def admit(**data):

        staff_id = generate_staff_id()

        user = User.objects.create_user(
            username=staff_id,
            email=data["email"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            password=staff_id,
            role=User.Role.TEACHER,
        )

        staff = Staff.objects.create(
            user=user,
            staff_id=staff_id,
            employment_date=data["employment_date"],
            department=data["department"],
            designation=data["designation"],
            qualification=data["qualification"],
            gender=data["gender"],
            phone=data["phone"],
            address=data["address"],
            passport=data.get("passport"),
        )

        return staff
    
class TeacherAssignmentService:

    @staticmethod
    @transaction.atomic
    def assign_subject(**data):

        return TeacherSubject.objects.create(
            **data
        )

    @staticmethod
    @transaction.atomic
    def assign_class_teacher(**data):

        return ClassTeacher.objects.create(
            **data
        )