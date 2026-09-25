import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Creates a superuser from env vars if one doesn't already exist. Safe to run on every deploy."

    def handle(self, *args, **options):
        User = get_user_model()
        username_field = User.USERNAME_FIELD  # 'username' or 'email', depending on your custom User model

        username = os.environ.get('DJANGO_SUPERUSER_USERNAME')
        email = os.environ.get('DJANGO_SUPERUSER_EMAIL', '')
        password = os.environ.get('DJANGO_SUPERUSER_PASSWORD')

        if not username or not password:
            self.stdout.write(self.style.WARNING(
                "DJANGO_SUPERUSER_USERNAME/PASSWORD not set -- skipping."
            ))
            return

        if User.objects.filter(**{username_field: username}).exists():
            self.stdout.write(f"Superuser '{username}' already exists -- skipping.")
            return

        create_kwargs = {username_field: username, 'password': password}
        if username_field != 'email':
            create_kwargs['email'] = email

        User.objects.create_superuser(**create_kwargs)
        self.stdout.write(self.style.SUCCESS(f"Superuser '{username}' created."))