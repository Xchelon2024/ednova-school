from django.db import transaction
from apps.accounts.models import User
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

        # Extract optional custom password if provided by admin
        custom_password = data.pop("password", None)
        role = data.pop("role", User.Role.TEACHER)

        user = User.objects.create_user(
            username=staff_id,
            email=data["email"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            password=custom_password if custom_password else None,  # Falls back to manager default if blank
            role=role,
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
            active=True,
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
        # Pop the teacher out so it acts as the unique identifier lookup
        teacher = data.pop("teacher")
        
        # update_or_create looks up the row by 'teacher' only.
        # If found, it updates it with the rest of the 'data' (like class_arm).
        # If not found, it creates a new row with teacher + data.
        class_teacher, created = ClassTeacher.objects.update_or_create(
            teacher=teacher,
            defaults=data
        )
        return class_teacher