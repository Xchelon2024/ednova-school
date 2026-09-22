from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager


class UserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")

        email = self.normalize_email(email)

        # Fallback default password logic if no password was provided
        if not password:
            role = extra_fields.get("role", User.Role.STUDENT)
            if role == User.Role.TEACHER:
                password = "Teacher@123"
            elif role == User.Role.STUDENT:
                password = "Student@123"
            else:
                password = "User@123"

        user = self.model(
            username=username,
            email=email,
            **extra_fields
        )

        user.set_password(password)  # Automatically hashes the password
        user.save(using=self._db)

        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", User.Role.SUPER_ADMIN)

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractUser):

    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Administrator"
        ADMIN = "ADMIN", "School Administrator"
        VICE_PRINCIPAL = "VICE_PRINCIPAL", "Vice Principal (Academic)"
        ACCOUNTANT = "ACCOUNTANT", "Accountant"
        TEACHER = "TEACHER", "Teacher"
        STUDENT = "STUDENT", "Student"

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
    )
    # apps/accounts/models.py
    must_change_password = models.BooleanField(default=True)

    objects = UserManager()

    def __str__(self):
        return self.get_full_name() or self.username\



