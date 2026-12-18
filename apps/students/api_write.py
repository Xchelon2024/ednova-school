"""JSON endpoints that change students: admit, edit and bulk upload. Admin and super admin only."""
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
import logging


from apps.academics.models import AcademicClass, AcademicSession, ClassArm
from apps.accounts.api_permissions import api_role_required
from apps.accounts.models import User

from . import bulk
from .forms import StudentAdmissionForm, StudentUpdateForm
from .models import Student
from .services import StudentAdmissionService

# Same roles as the existing admit_student and bulk_upload_students pages.
CAN_CHANGE_STUDENTS = [User.Role.ADMIN, User.Role.SUPER_ADMIN]

FORM_FIELDS = [
    "first_name", "last_name", "email", "admission_date", "academic_session", "academic_class",
    "class_arm", "date_of_birth", "gender", "address", "state_of_origin", "local_government",
    "blood_group", "genotype", "religion", "guardian_name", "guardian_phone", "guardian_email",
    "guardian_address", "guardian_relationship",
]

logger = logging.getLogger(__name__)
def _choices(field):
    return [{"value": v, "label": str(l)} for v, l in Student._meta.get_field(field).flatchoices]


def _form_errors(form):
    out = {}
    for field, errs in form.errors.items():
        out["_form" if field == "__all__" else field] = [str(e) for e in errs]
    return out


def _invalid(errors):
    return JsonResponse({"error": "Some details need fixing. They are marked below.", "errors": errors}, status=400)


def _check_arm(cleaned, errors):
    cls, arm = cleaned.get("academic_class"), cleaned.get("class_arm")
    if cls and arm and arm.academic_class_id != cls.id:
        errors.setdefault("class_arm", []).append("This arm does not belong to the selected class.")


@never_cache
@require_GET
@api_role_required(CAN_CHANGE_STUDENTS)
def form_options_api(request):
    arms = {}
    for arm in ClassArm.objects.order_by("name"):
        arms.setdefault(arm.academic_class_id, []).append({"id": arm.id, "name": arm.name})
    return JsonResponse(
        {
            "sessions": [
                {"id": s.id, "name": s.name, "isCurrent": s.is_current} for s in AcademicSession.objects.all()
            ],
            "classes": [
                {"id": c.id, "name": c.name, "arms": arms.get(c.id, [])} for c in AcademicClass.objects.order_by("name")
            ],
            "genders": _choices("gender"),
            "bloodGroups": _choices("blood_group"),
            "genotypes": _choices("genotype"),
            "religions": _choices("religion"),
            "relationships": _choices("guardian_relationship"),
        }
    )


@require_POST
@api_role_required(CAN_CHANGE_STUDENTS)
def admit_api(request):
    form = StudentAdmissionForm(request.POST, request.FILES)
    form.is_valid()
    errors = _form_errors(form)
    cleaned = form.cleaned_data
    email = cleaned.get("email")
    if email and User.objects.filter(email__iexact=email).exists():
        errors.setdefault("email", []).append("An account with this email already exists.")
    _check_arm(cleaned, errors)
    if errors:
        return _invalid(errors)

    data = dict(cleaned)
    passport = data.pop("passport", None)
    try:
        with transaction.atomic():
            student = StudentAdmissionService.admit(**data)
            if passport:  # the service does not save the photo, so save it here
                student.passport = passport
                student.save()
    except IntegrityError:
        return _invalid({"email": ["An account with this email already exists."]})

    return JsonResponse(
        {
            "student": {
                "id": student.id,
                "fullName": student.full_name,
                "registrationNumber": student.registration_number,
                "loginName": student.user.username,
            }
        },
        status=201,
    )


@never_cache
@require_GET
@api_role_required(CAN_CHANGE_STUDENTS)
def edit_data_api(request, pk):
    try:
        s = Student.objects.select_related("user").get(pk=pk)
    except Student.DoesNotExist:
        return JsonResponse({"error": "Student not found."}, status=404)
    values = {
        "first_name": s.user.first_name,
        "last_name": s.user.last_name,
        "email": s.user.email,
        "admission_date": s.admission_date.isoformat(),
        "academic_session": s.academic_session_id,
        "academic_class": s.academic_class_id,
        "class_arm": s.class_arm_id,
        "date_of_birth": s.date_of_birth.isoformat(),
        "gender": s.gender,
        "address": s.address,
        "state_of_origin": s.state_of_origin,
        "local_government": s.local_government,
        "blood_group": s.blood_group,
        "genotype": s.genotype,
        "religion": s.religion,
        "guardian_name": s.guardian_name,
        "guardian_phone": s.guardian_phone,
        "guardian_email": s.guardian_email,
        "guardian_address": s.guardian_address,
        "guardian_relationship": s.guardian_relationship,
        "active": s.active,
    }
    try:
        passport = s.passport.url if s.passport else None
    except ValueError:
        passport = None
    return JsonResponse(
        {
            "id": s.id,
            "fullName": s.full_name,
            "registrationNumber": s.registration_number,
            "passport": passport,
            "values": values,
        }
    )


@require_POST
@api_role_required(CAN_CHANGE_STUDENTS)
def update_api(request, pk):
    try:
        student = Student.objects.select_related("user").get(pk=pk)
    except Student.DoesNotExist:
        return JsonResponse({"error": "Student not found."}, status=404)

    form = StudentUpdateForm(request.POST, request.FILES, instance=student)
    form.is_valid()
    errors = _form_errors(form)
    cleaned = form.cleaned_data
    email = cleaned.get("email")
    if email and User.objects.filter(email__iexact=email).exclude(pk=student.user_id).exists():
        errors.setdefault("email", []).append("Another account already uses this email.")
    _check_arm(cleaned, errors)
    if errors:
        return _invalid(errors)

    try:
        with transaction.atomic():
            form.save()
            user = student.user
            user.first_name = cleaned["first_name"]
            user.last_name = cleaned["last_name"]
            user.email = cleaned["email"]
            user.save()
    except IntegrityError:
        return _invalid({"email": ["Another account already uses this email."]})
    return JsonResponse({"student": {"id": student.id, "fullName": student.full_name}})


def _bulk_target(request):
    """The class, arm and session every row in the file is admitted to."""
    cls = AcademicClass.objects.filter(pk=request.POST.get("academic_class") or 0).first()
    arm = ClassArm.objects.filter(pk=request.POST.get("class_arm") or 0).first()
    if not cls:
        return None, None, None, "Choose the class these students are joining."
    if not arm or arm.academic_class_id != cls.id:
        return None, None, None, "Choose an arm that belongs to that class."
    session = AcademicSession.objects.filter(is_current=True).first()
    if not session:
        return None, None, None, "No current academic session has been set. Set one in Academics first."
    f = request.FILES.get("file")
    if not f:
        return None, None, None, "Choose a spreadsheet to upload."
    return cls, arm, session, None


def _prepare(request):
    cls, arm, session, problem = _bulk_target(request)
    if problem:
        return None, JsonResponse({"error": problem}, status=400)
    try:
        rows = bulk.read_sheet(request.FILES["file"])
    except bulk.SheetError as e:
        return None, JsonResponse({"error": str(e)}, status=400)
    return (cls, arm, session, bulk.check_rows(rows)), None


@require_POST
@api_role_required(CAN_CHANGE_STUDENTS)
def bulk_preview_api(request):
    prepared, err = _prepare(request)
    if err:
        return err
    _, _, _, checked = prepared
    ok = sum(1 for r in checked if not r["errors"])
    return JsonResponse(
        {
            "rows": [{k: r[k] for k in ("row", "name", "email", "errors")} | {"ok": not r["errors"]} for r in checked],
            "okCount": ok,
            "errorCount": len(checked) - ok,
        }
    )


@require_POST
@api_role_required(CAN_CHANGE_STUDENTS)
def bulk_import_api(request):
    prepared, err = _prepare(request)
    if err:
        return err
    cls, arm, session, checked = prepared

    imported, skipped = 0, []
    for r in checked:
        if r["errors"]:
            skipped.append({
                "row": r["row"],
                "name": r["name"],
                "email": r.get("email", ""),
                "errors": r["errors"],
            })
            continue
        try:
            with transaction.atomic():
                StudentAdmissionService.admit(
                    **r["data"],
                    admission_date=timezone.localdate(),
                    academic_session=session,
                    academic_class=cls,
                    class_arm=arm,
                )
            imported += 1
        except Exception as exc:
            logger.exception("Bulk import failed for row %s", r["row"])
            skipped.append({
                "row": r["row"],
                "name": r["name"],
                "email": r["data"]["email"],
                "errors": [f"Could not be saved: {type(exc).__name__}: {str(exc)[:160]}"],
            })
    return JsonResponse({"imported": imported, "skipped": skipped})