"""JSON endpoints for the Staff module. Same rules as the existing staff pages:
admin and super admin manage staff; a teacher only sees their own page."""
from collections import defaultdict

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.paginator import EmptyPage, Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.academics.models import AcademicSession, AcademicTerm, ClassArm, ClassSubject
from apps.accounts.api_permissions import api_role_required
from apps.accounts.models import User
from apps.attendance.api import _day_status
from apps.attendance.models import AttendanceRecord
from apps.students.models import Student

from .forms import StaffAdmissionForm, StaffUpdateForm
from .models import ClassTeacher, Department, Staff, TeacherSubject
from .services import StaffAdmissionService

# Same roles as the existing staff pages (role_required in apps/staff/views.py).
MANAGERS = [User.Role.ADMIN, User.Role.SUPER_ADMIN]
OWN_PAGE = [User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]
PAGE_SIZE = 20

# A staff account can be any of these. Students are never staff.
STAFF_ROLES = [User.Role.ADMIN, User.Role.VICE_PRINCIPAL, User.Role.ACCOUNTANT, User.Role.TEACHER]


def _is_super(user):
    return user.is_superuser or user.role == User.Role.SUPER_ADMIN


def _allowed_roles(user):
    roles = ([User.Role.SUPER_ADMIN] if _is_super(user) else []) + STAFF_ROLES
    return [{"value": str(r), "label": User.Role(r).label} for r in roles]


def _passport_url(staff):
    try:
        return staff.passport.url if staff.passport else None
    except ValueError:
        return None


def _form_errors(form):
    out = {}
    for field, errs in form.errors.items():
        out["_form" if field == "__all__" else field] = [str(e) for e in errs]
    return out


def _invalid(errors):
    return JsonResponse({"error": "Some details need fixing. They are marked below.", "errors": errors}, status=400)


def _not_found():
    return JsonResponse({"error": "Staff member not found."}, status=404)


def _password_problems(password, user=None):
    try:
        validate_password(password, user)
    except ValidationError as e:
        return list(e.messages)
    return []


def _int(value, default, low=1):
    try:
        return max(int(value), low)
    except (TypeError, ValueError):
        return default


def _arm_label(arm):
    return f"{arm.academic_class.name} {arm.name}"


def _row(s, class_arm=None, subjects=0):
    return {
        "id": s.id,
        "fullName": s.full_name or s.user.username,
        "staffId": s.staff_id,
        "role": s.user.role,
        "roleLabel": s.user.get_role_display(),
        "department": s.department.name if s.department else "",
        "designation": s.designation,
        "phone": s.phone,
        "email": s.user.email,
        "active": s.active,
        "passport": _passport_url(s),
        "classTeacherOf": class_arm,
        "subjectCount": subjects,
    }


def _class_teacher_of(staff):
    try:
        ct = staff.class_teacher_assignment
    except ClassTeacher.DoesNotExist:
        return None
    return ct if ct.active else None


# ----------------------------------------------------------------------------- directory


@never_cache
@require_GET
@api_role_required(MANAGERS)
def staff_list_api(request):
    q = request.GET.get("q", "").strip()[:100]
    dept = request.GET.get("department", "").strip()
    status = request.GET.get("status", "all")

    staff = (
        Staff.objects.select_related("user", "department", "class_teacher_assignment__class_arm__academic_class")
        .annotate(subjects=Count("subject_assignments", filter=Q(subject_assignments__active=True), distinct=True))
        .order_by("user__first_name", "user__last_name", "id")
    )
    for word in q.split():
        staff = staff.filter(
            Q(user__first_name__icontains=word)
            | Q(user__last_name__icontains=word)
            | Q(staff_id__icontains=word)
            | Q(designation__icontains=word)
        )
    if dept == "none":
        staff = staff.filter(department__isnull=True)
    elif dept.isdigit():
        staff = staff.filter(department_id=int(dept))
    if status == "active":
        staff = staff.filter(active=True)
    elif status == "inactive":
        staff = staff.filter(active=False)

    paginator = Paginator(staff, PAGE_SIZE)
    try:
        page = paginator.page(_int(request.GET.get("page"), 1))
    except EmptyPage:
        page = paginator.page(paginator.num_pages)

    results = []
    for s in page.object_list:
        ct = None
        try:
            if s.class_teacher_assignment.active:
                ct = _arm_label(s.class_teacher_assignment.class_arm)
        except ClassTeacher.DoesNotExist:
            pass
        results.append(_row(s, ct, s.subjects))

    departments = list(Department.objects.annotate(n=Count("staff")).order_by("name"))
    total = Staff.objects.count()
    active = Staff.objects.filter(active=True).count()
    return JsonResponse(
        {
            "results": results,
            "count": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,
            "pageSize": PAGE_SIZE,
            "departments": [{"id": d.id, "name": d.name, "count": d.n} for d in departments],
            "noDepartment": Staff.objects.filter(department__isnull=True).count(),
            "summary": {"total": total, "active": active, "inactive": total - active},
        }
    )


def _assignments(staff):
    rows = (
        TeacherSubject.objects.filter(teacher=staff)
        .select_related("academic_class", "class_arm", "subject")
        .order_by("academic_class__name", "class_arm__name", "subject__name")
    )
    return [
        {
            "id": a.id,
            "className": a.academic_class.name,
            "armName": a.class_arm.name,
            "subject": a.subject.name,
            "active": a.active,
        }
        for a in rows
    ]


@never_cache
@require_GET
@api_role_required(MANAGERS)
def staff_detail_api(request, pk):
    try:
        s = Staff.objects.select_related("user", "department").get(pk=pk)
    except Staff.DoesNotExist:
        return _not_found()
    ct = _class_teacher_of(s)
    data = _row(s, _arm_label(ct.class_arm) if ct else None, 0)
    assignments = _assignments(s)
    data.update(
        {
            "firstName": s.user.first_name,
            "lastName": s.user.last_name,
            "employmentDate": s.employment_date.isoformat(),
            "qualification": s.qualification,
            "gender": s.gender,
            "genderLabel": s.get_gender_display(),
            "address": s.address,
            "assignments": assignments,
            "subjectCount": sum(1 for a in assignments if a["active"]),
            "classTeacher": {"armId": ct.class_arm_id, "label": _arm_label(ct.class_arm)} if ct else None,
            # An admin cannot change a super admin's account (see the edit endpoints).
            "canEdit": _is_super(request.user) or s.user.role != User.Role.SUPER_ADMIN,
        }
    )
    return JsonResponse({"staff": data})


# ----------------------------------------------------------------------------- admit and edit


@never_cache
@require_GET
@api_role_required(MANAGERS)
def options_api(request):
    return JsonResponse(
        {
            "departments": [{"value": str(d.id), "label": d.name} for d in Department.objects.order_by("name")],
            "genders": [{"value": v, "label": str(l)} for v, l in Staff._meta.get_field("gender").flatchoices],
            "roles": _allowed_roles(request.user),
        }
    )


@require_POST
@api_role_required(MANAGERS)
def admit_api(request):
    form = StaffAdmissionForm(request.POST, request.FILES)
    form.is_valid()
    errors = _form_errors(form)
    cleaned = form.cleaned_data

    role = cleaned.get("role")
    if role and role not in {r["value"] for r in _allowed_roles(request.user)}:
        errors["role"] = ["You cannot give this role. Choose another."]
    email = cleaned.get("email")
    if email and User.objects.filter(email__iexact=email).exists():
        errors.setdefault("email", []).append("An account with this email already exists.")
    password = cleaned.get("password")
    if password:
        problems = _password_problems(password)
        if problems:
            errors["password"] = problems
    if errors:
        return _invalid(errors)

    try:
        with transaction.atomic():
            staff = StaffAdmissionService.admit(**cleaned)
    except IntegrityError:
        return JsonResponse(
            {"error": "The new staff ID or email is already in use. Check the email, then try again. If it keeps happening, tell the person who looks after the system."},
            status=400,
        )
    return JsonResponse(
        {"staff": {"id": staff.id, "fullName": staff.full_name, "staffId": staff.staff_id, "loginName": staff.user.username}},
        status=201,
    )


EDIT_FIELDS = ["first_name", "last_name", "email", "employment_date", "department", "designation", "qualification", "gender", "phone", "address", "active"]


@never_cache
@require_GET
@api_role_required(MANAGERS)
def edit_data_api(request, pk):
    try:
        s = Staff.objects.select_related("user").get(pk=pk)
    except Staff.DoesNotExist:
        return _not_found()
    if s.user.role == User.Role.SUPER_ADMIN and not _is_super(request.user):
        return JsonResponse({"error": "Only a super administrator can change a super administrator's account."}, status=403)
    values = {
        "first_name": s.user.first_name,
        "last_name": s.user.last_name,
        "email": s.user.email,
        "employment_date": s.employment_date.isoformat(),
        "department": s.department_id,
        "designation": s.designation,
        "qualification": s.qualification,
        "gender": s.gender,
        "phone": s.phone,
        "address": s.address,
        "active": s.active,
    }
    return JsonResponse(
        {"id": s.id, "fullName": s.full_name, "staffId": s.staff_id, "role": s.user.get_role_display(), "passport": _passport_url(s), "values": values}
    )


@require_POST
@api_role_required(MANAGERS)
def update_api(request, pk):
    try:
        staff = Staff.objects.select_related("user").get(pk=pk)
    except Staff.DoesNotExist:
        return _not_found()
    if staff.user.role == User.Role.SUPER_ADMIN and not _is_super(request.user):
        return JsonResponse({"error": "Only a super administrator can change a super administrator's account."}, status=403)

    was_active = staff.active
    form = StaffUpdateForm(request.POST, request.FILES, instance=staff)
    form.is_valid()
    errors = _form_errors(form)
    cleaned = form.cleaned_data
    email = cleaned.get("email")
    if email and User.objects.filter(email__iexact=email).exclude(pk=staff.user_id).exists():
        errors.setdefault("email", []).append("Another account already uses this email.")
    password = cleaned.get("password")
    if password:
        problems = _password_problems(password, staff.user)
        if problems:
            errors["password"] = problems
    if errors:
        return _invalid(errors)

    try:
        with transaction.atomic():
            updated = form.save()
            if was_active and not updated.active:
                TeacherSubject.objects.filter(teacher=updated, active=True).update(active=False)
    except IntegrityError:
        return _invalid({"email": ["Another account already uses this email."]})
    return JsonResponse(
        {
            "staff": {"id": updated.id, "fullName": updated.full_name},
            "deactivated": was_active and not updated.active,
            "activated": (not was_active) and updated.active,
        }
    )


# ----------------------------------------------------------------------------- subjects taught


def _slots():
    """Every class + arm + subject that can be taught, keyed "classSubjectId:armId" (same keys as the old page)."""
    arms = defaultdict(list)
    for arm in ClassArm.objects.select_related("academic_class").order_by("name"):
        arms[arm.academic_class_id].append(arm)
    slots = {}
    subjects = (
        ClassSubject.objects.select_related("academic_class", "subject")
        .filter(active=True)
        .order_by("academic_class__name", "subject__name")
    )
    for cs in subjects:
        for arm in arms.get(cs.academic_class_id, []):
            slots[f"{cs.id}:{arm.id}"] = (cs, arm)
    return slots


@require_http_methods(["GET", "POST"])
@api_role_required(MANAGERS)
def subjects_api(request, pk):
    try:
        teacher = Staff.objects.select_related("user").get(pk=pk)
    except Staff.DoesNotExist:
        return _not_found()
    slots = _slots()

    if request.method == "POST":
        if not teacher.active:
            return JsonResponse({"error": "This staff member is inactive. Make them active before giving them subjects."}, status=400)
        import json

        try:
            body = json.loads(request.body or b"{}")
        except ValueError:
            return JsonResponse({"error": "That request could not be read."}, status=400)
        keys = body.get("slots")
        if not isinstance(keys, list):
            return JsonResponse({"error": "That request could not be read."}, status=400)
        chosen = {k for k in keys if isinstance(k, str) and k in slots}
        wanted = {(slots[k][0].academic_class_id, slots[k][1].id, slots[k][0].subject_id) for k in chosen}

        taken = []
        with transaction.atomic():
            for ts in TeacherSubject.objects.filter(teacher=teacher):
                if (ts.academic_class_id, ts.class_arm_id, ts.subject_id) not in wanted:
                    ts.delete()
            for k in sorted(chosen):
                cs, arm = slots[k]
                existing = (
                    TeacherSubject.objects.select_related("teacher__user")
                    .filter(academic_class=cs.academic_class, class_arm=arm, subject=cs.subject)
                    .first()
                )
                if existing and existing.teacher_id != teacher.id:
                    taken.append(f"{cs.subject.name} ({_arm_label(arm)}) from {existing.teacher.full_name}")
                TeacherSubject.objects.update_or_create(
                    academic_class=cs.academic_class,
                    class_arm=arm,
                    subject=cs.subject,
                    defaults={"teacher": teacher, "active": True},
                )
        return JsonResponse({"saved": len(chosen), "reassigned": taken})

    mine_and_others = {
        (ts.academic_class_id, ts.class_arm_id, ts.subject_id): ts
        for ts in TeacherSubject.objects.select_related("teacher__user")
    }
    rows = []
    for key, (cs, arm) in slots.items():
        ts = mine_and_others.get((cs.academic_class_id, arm.id, cs.subject_id))
        rows.append(
            {
                "key": key,
                "classId": cs.academic_class_id,
                "className": cs.academic_class.name,
                "armId": arm.id,
                "armName": arm.name,
                "subject": cs.subject.name,
                "mine": bool(ts and ts.teacher_id == teacher.id),
                "otherTeacher": ts.teacher.full_name if ts and ts.teacher_id != teacher.id else None,
            }
        )
    return JsonResponse({"teacher": {"id": teacher.id, "fullName": teacher.full_name, "active": teacher.active}, "slots": rows})


# ----------------------------------------------------------------------------- class teachers


@require_http_methods(["GET", "POST"])
@api_role_required(MANAGERS)
def class_teachers_api(request):
    if request.method == "POST":
        import json

        try:
            body = json.loads(request.body or b"{}")
            teacher = Staff.objects.select_related("user").filter(pk=body.get("teacher"), active=True).first()
            arm = ClassArm.objects.select_related("academic_class").filter(pk=body.get("class_arm")).first()
        except (ValueError, TypeError):
            return JsonResponse({"error": "That request could not be read."}, status=400)
        if not teacher:
            return JsonResponse({"error": "Choose an active staff member."}, status=400)
        if not arm:
            return JsonResponse({"error": "Choose a class."}, status=400)

        replaced = moved_from = None
        with transaction.atomic():
            old = ClassTeacher.objects.select_related("teacher__user").filter(class_arm=arm).exclude(teacher=teacher).first()
            if old:
                replaced = old.teacher.full_name
                old.delete()
            mine = ClassTeacher.objects.select_related("class_arm__academic_class").filter(teacher=teacher).first()
            if mine and mine.class_arm_id != arm.id:
                moved_from = _arm_label(mine.class_arm)
            ClassTeacher.objects.update_or_create(teacher=teacher, defaults={"class_arm": arm, "active": True})
        return JsonResponse({"teacher": teacher.full_name, "class": _arm_label(arm), "replaced": replaced, "movedFrom": moved_from})

    assignments = ClassTeacher.objects.select_related("teacher__user", "class_arm__academic_class")
    by_arm = {a.class_arm_id: a for a in assignments}
    arms = ClassArm.objects.select_related("academic_class").order_by("academic_class__name", "name")
    return JsonResponse(
        {
            "arms": [
                {
                    "id": arm.id,
                    "label": _arm_label(arm),
                    "teacherId": by_arm[arm.id].teacher_id if arm.id in by_arm else None,
                    "teacherName": by_arm[arm.id].teacher.full_name if arm.id in by_arm else None,
                    "active": by_arm[arm.id].active if arm.id in by_arm else None,
                }
                for arm in arms
            ],
            "teachers": [
                {
                    "id": s.id,
                    "fullName": s.full_name,
                    "staffId": s.staff_id,
                    "currentArm": _arm_label(s.class_teacher_assignment.class_arm)
                    if hasattr(s, "class_teacher_assignment")
                    else None,
                }
                for s in Staff.objects.filter(active=True)
                .select_related("user", "class_teacher_assignment__class_arm__academic_class")
                .order_by("user__first_name", "user__last_name")
            ],
        }
    )


# ----------------------------------------------------------------------------- a teacher's own page


@never_cache
@require_GET
@api_role_required(OWN_PAGE)
def my_page_api(request):
    try:
        staff = Staff.objects.select_related("user", "department").get(user=request.user, active=True)
    except Staff.DoesNotExist:
        return JsonResponse({"error": "There is no active staff profile for your account. Ask the school office."}, status=404)

    ct = (
        ClassTeacher.objects.filter(teacher=staff, active=True).select_related("class_arm__academic_class").first()
    )
    class_teacher = None
    if ct:
        students = Student.objects.filter(class_arm=ct.class_arm, active=True)
        session = AcademicSession.objects.filter(is_current=True).first()
        term = AcademicTerm.objects.filter(academic_session=session, is_current=True).first() if session else None
        present_pct = None
        marked_today = False
        school_day, reason = True, ""
        if session and term:
            school_day, reason = _day_status(session, term, timezone.localdate())
            today = AttendanceRecord.objects.filter(
                student__class_arm=ct.class_arm, academic_session=session, academic_term=term, date=timezone.localdate()
            )
            total = today.count()
            if total:
                marked_today = True
                present_pct = round(today.filter(status__in=["present", "late"]).count() * 100 / total)
        class_teacher = {
            "armId": ct.class_arm_id,
            "classId": ct.class_arm.academic_class_id,
            "label": _arm_label(ct.class_arm),
            "students": students.count(),
            "boys": students.filter(gender__iexact="Male").count(),
            "girls": students.filter(gender__iexact="Female").count(),
            "markedToday": marked_today,
            "schoolDay": school_day,
            "noRegisterReason": reason,
            "presentToday": present_pct,
        }

    assignments = [a for a in _assignments(staff) if a["active"]]
    return JsonResponse(
        {
            "staff": {
                "id": staff.id,
                "fullName": staff.full_name,
                "staffId": staff.staff_id,
                "department": staff.department.name if staff.department else "",
                "designation": staff.designation,
                "passport": _passport_url(staff),
            },
            "classTeacher": class_teacher,
            "assignments": assignments,
            "subjectCount": len({a["subject"] for a in assignments}),
            "classCount": len({(a["className"], a["armName"]) for a in assignments}),
        }
    )
