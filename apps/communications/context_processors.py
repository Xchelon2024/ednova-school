from apps.accounts.models import User
from apps.students.models import Student
from .models import MessageThread


def unread_messages_count(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"unread_messages_count": 0}

    if request.user.role == User.Role.STUDENT:
        student = Student.objects.filter(user=request.user).first()
        if not student:
            return {"unread_messages_count": 0}
        count = MessageThread.objects.filter(
            student=student, is_read_by_student=False
        ).count()
        return {"unread_messages_count": count}

    if request.user.role in (User.Role.ADMIN, User.Role.SUPER_ADMIN):
        count = MessageThread.objects.filter(is_read_by_admin=False).count()
        return {"unread_messages_count": count}

    return {"unread_messages_count": 0}