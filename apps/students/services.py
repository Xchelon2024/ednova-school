
from django.db import transaction

from apps.accounts.models import User
from apps.academics.models import ClassSubject

from .models import Student, StudentSubject
from .utils import generate_registration_number


class StudentAdmissionService:

    @staticmethod
    @transaction.atomic
    def admit(**data):
        registration_number = generate_registration_number()

        # Extract optional password from form data if provided (defaults to None if blank)
        custom_password = data.pop("password", None)

        user = User.objects.create_user(
            username=registration_number,
            email=data["email"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            role=User.Role.STUDENT,
            password=custom_password if custom_password else None,  # Falls back to default if empty
        )

        student = Student.objects.create(
            user=user,
            registration_number=registration_number,
            admission_number=registration_number,
            admission_date=data["admission_date"],
            academic_session=data["academic_session"],
            academic_class=data["academic_class"],
            class_arm=data["class_arm"],
            date_of_birth=data["date_of_birth"],
            gender=data["gender"],
            address=data["address"],
            state_of_origin=data["state_of_origin"],
            local_government=data["local_government"],
            blood_group=data["blood_group"],
            genotype=data["genotype"],
            religion=data["religion"],
            guardian_name=data["guardian_name"],
            guardian_phone=data["guardian_phone"],
            guardian_email=data["guardian_email"],
            guardian_address=data["guardian_address"],
            guardian_relationship=data["guardian_relationship"],
            active=True,
        )

        StudentAdmissionService.assign_subjects(student)

        return student
    

    @staticmethod
    def assign_subjects(student):
        class_subjects = ClassSubject.objects.filter(
            academic_class=student.academic_class, active=True
        )

        student_subjects = [
            StudentSubject(
                student=student,
                class_subject=item,
            )
            for item in class_subjects
        ]

        StudentSubject.objects.bulk_create(
            student_subjects,
            ignore_conflicts=True,
        )
