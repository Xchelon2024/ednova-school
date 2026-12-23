"""Who must sign in with Google, and who may still use a password."""
from django.conf import settings

from apps.accounts.models import User

# Everyone except students. Students keep their username and password.
GOOGLE_ROLES = {
    User.Role.SUPER_ADMIN,
    User.Role.ADMIN,
    User.Role.VICE_PRINCIPAL,
    User.Role.ACCOUNTANT,
    User.Role.TEACHER,
}


def google_enabled():
    """Google sign-in is on only when both keys are set in the environment."""
    return bool(
        getattr(settings, "GOOGLE_CLIENT_ID", "") and getattr(settings, "GOOGLE_CLIENT_SECRET", "")
    )


def google_required_for(user):
    """
    True when this person must use Google instead of a password.

    Superusers are exempt on purpose: they are the way back in if Google
    sign-in is ever misconfigured ("break-glass" account). Setting
    GOOGLE_ENFORCE_STAFF=0 in the environment switches the rule off for everyone.
    """
    return bool(
        google_enabled()
        and getattr(settings, "GOOGLE_ENFORCE_STAFF", True)
        and user.role in GOOGLE_ROLES
        and not user.is_superuser
    )
