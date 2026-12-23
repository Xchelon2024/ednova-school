from django.contrib.auth.backends import ModelBackend

from .policy import google_required_for


class PasswordBackend(ModelBackend):
    """Normal username and password check, except for people who must use Google.

    This sits underneath every password login (the React page, the old Bootstrap
    login page and the Django admin), so no side door is left open.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user is not None and google_required_for(user):
            return None
        return user


class GoogleBackend(ModelBackend):
    """Marks a session that was opened through Google. It never checks a password."""

    def authenticate(self, request, **kwargs):
        return None
