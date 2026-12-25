from django.core.paginator import EmptyPage, Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.academics.models import AcademicClass, ClassArm, ClassSubject
from apps.accounts.api_permissions import api_role_required
from apps.accounts.models import User

from .access import limited_to_own_class, visible_students
from .models import Student

# Same roles as the existing student_list and student_detail pages.
CAN_VIEW_STUDENTS = [User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER]

PAGE_SIZE = 25
MAX_PAGE_SIZE = 100


def _display(obj, field):
    """Human label for a choices field, or '' when it is empty."""
    value = getattr(obj, field)
    return getattr(obj, f"get_{field}_display")() if value else ""


def _passport_url(student):
    try:
        return student.passport.url if student.passport else None
    except ValueError:
        return None


def _row(s):
    return {
        "id": s.id,
        "fullName": s.full_name or s.user.username,
        "registrationNumber": s.registration_number,
        "admissionNumber": s.admission_number,
        "className": s.academic_class.name,
        "armName": s.class_arm.name,
        "gender": s.gender,
        "genderLabel": _display(s, "gender"),
        "guardianName": s.guardian_name,
        "guardianPhone": s.guardian_phone,
        "active": s.active,
        "passport": _passport_url(s),
    }


def _int(value, default, low=1, high=None):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    n = max(n, low)
    return min(n, high) if high else n


@never_cache
@require_GET
@api_role_required(CAN_VIEW_STUDENTS)
def student_list_api(request):
    q = request.GET.get("q", "").strip()[:100]
    class_id = request.GET.get("class_id", "").strip()
    arm_id = request.GET.get("arm_id", "").strip()
    status = request.GET.get("status", "all")

    mine = visible_students(request.user)
    students = mine.select_related("user", "academic_class", "class_arm").order_by(
        "user__first_name", "user__last_name", "id"
    )

    if q:
        # Every word must match somewhere, so "ade ola" finds Adebayo Olatunji.
        for word in q.split():
            students = students.filter(
                Q(user__first_name__icontains=word)
                | Q(user__last_name__icontains=word)
                | Q(registration_number__icontains=word)
                | Q(admission_number__icontains=word)
                | Q(guardian_name__icontains=word)
            )
    if class_id.isdigit():
        students = students.filter(academic_class_id=int(class_id))
        if arm_id.isdigit():
            students = students.filter(class_arm_id=int(arm_id))
    if status == "active":
        students = students.filter(active=True)
    elif status == "inactive":
        students = students.filter(active=False)

    page_size = _int(request.GET.get("page_size"), PAGE_SIZE, high=MAX_PAGE_SIZE)
    paginator = Paginator(students, page_size)
    try:
        page = paginator.page(_int(request.GET.get("page"), 1))
    except EmptyPage:
        page = paginator.page(paginator.num_pages)

    # Side panel: classes, arms and counts for everyone this user may see, not just this search.
    counted = Count("student", filter=Q(student__in=mine), distinct=True)
    classes = AcademicClass.objects.annotate(count=counted).order_by("name")
    arms = ClassArm.objects.annotate(count=counted).order_by("name")
    if limited_to_own_class(request.user):
        classes = classes.filter(count__gt=0)
        arms = arms.filter(count__gt=0)
    arms_by_class = {}
    for arm in arms:
        arms_by_class.setdefault(arm.academic_class_id, []).append(
            {"id": arm.id, "name": arm.name, "count": arm.count}
        )

    gender_labels = dict(Student._meta.get_field("gender").choices)
    genders = [
        {"value": g["gender"], "label": gender_labels.get(g["gender"], g["gender"]), "count": g["n"]}
        for g in mine.values("gender").annotate(n=Count("id")).order_by("gender")
    ]
    total = mine.count()
    active = mine.filter(active=True).count()

    return JsonResponse(
        {
            "results": [_row(s) for s in page.object_list],
            "count": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,
            "pageSize": page_size,
            "classes": [
                {"id": c.id, "name": c.name, "count": c.count, "arms": arms_by_class.get(c.id, [])}
                for c in classes
            ],
            "summary": {"total": total, "active": active, "inactive": total - active, "genders": genders},
        }
    )


@never_cache
@require_GET
@api_role_required(CAN_VIEW_STUDENTS)
def student_detail_api(request, pk):
    try:
        s = (
            visible_students(request.user).select_related("user", "academic_class", "class_arm", "academic_session").get(pk=pk)
        )
    except Student.DoesNotExist:
        return JsonResponse({"error": "Student not found."}, status=404)

    
    subjects = [
    {
        "id": cs.id,
        "name": cs.subject.name,
        "code": cs.subject.code,
        "is_compulsory": cs.is_compulsory,
        "active": cs.active,
    }
    for cs in ClassSubject.objects.filter(
        academic_class=s.academic_class,
        active=True,
    ).select_related("subject").order_by("subject__name")
]
    

    data = _row(s)
    data.update(
        {
            "firstName": s.user.first_name,
            "lastName": s.user.last_name,
            "email": s.user.email,
            "admissionDate": s.admission_date.isoformat(),
            "session": s.academic_session.name,
            "dateOfBirth": s.date_of_birth.isoformat(),
            "address": s.address,
            "stateOfOrigin": s.state_of_origin,
            "localGovernment": s.local_government,
            "bloodGroup": _display(s, "blood_group"),
            "genotype": _display(s, "genotype"),
            "religion": _display(s, "religion"),
            "guardian": {
                "name": s.guardian_name,
                "relationship": _display(s, "guardian_relationship"),
                "phone": s.guardian_phone,
                "email": s.guardian_email,
                "address": s.guardian_address,
            },
            "subjects": subjects,
        }
    )
    return JsonResponse({"student": data})
