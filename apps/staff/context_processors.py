from apps.staff.models import ClassTeacher

def teacher_assignment_context(request):
    if request.user.is_authenticated and (request.user.role == 'TEACHER' or hasattr(request.user, 'staff_profile')):
        teacher = getattr(request.user, 'staff_profile', None)
        if teacher:
            assignment = ClassTeacher.objects.filter(teacher=teacher, active=True).select_related('class_arm').first()
            return {'class_teacher_assignment': assignment}
    return {'class_teacher_assignment': None}