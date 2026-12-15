"""JSON endpoints for the attendance register, history and dashboard figures.

Rules copied from apps/attendance/views.py:
  - admin and super admin can use every class arm, teachers only the arm they are class teacher of
  - a register can only be saved on a school day: inside the term, not a weekend,
    and not marked as a non-school day in SchoolCalendar
  - "present" for percentages means present or late
"""
import datetime
import json

from django.core.paginator import EmptyPage, Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.academics.models import AcademicSession, AcademicTerm, ClassArm
from apps.accounts.api_permissions import api_role_required
from apps.accounts.models import User
from apps.staff.models import ClassTeacher
from apps.students.models import Student
from core.models import SchoolCalendar

from .models import AttendanceRecord

CAN_USE_ATTENDANCE = [User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.TEACHER]
STATUSES = [s for s, _ in AttendanceRecord.STATUS_CHOICES]
HISTORY_PAGE_SIZE = 50


class Unavailable(Exception):
    pass


def _setup():
    session = AcademicSession.objects.filter(is_current=True).first()
    if not session:
        raise Unavailable("No current academic session has been set. Ask the administrator to set one in Academics.")
    term = (
        AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
        or AcademicTerm.objects.filter(academic_session=session).order_by("start_date").first()
    )
    if not term:
        raise Unavailable("The current session has no term yet. Ask the administrator to add one in Academics.")
    return session, term


def _unavailable(e):
    return JsonResponse({"error": str(e)}, status=409)


def _allowed_arms(user):
    arms = ClassArm.objects.select_related("academic_class").order_by("academic_class__name", "name")
    if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.SUPER_ADMIN):
        return arms
    staff = getattr(user, "staff_profile", None)
    if not staff or not staff.active:
        return arms.none()
    return arms.filter(class_teacher__teacher=staff, class_teacher__active=True)


def _arm_name(arm):
    return f"{arm.academic_class.name} {arm.name}"


def _day_status(session, term, day):
    """Return (is_school_day, reason). reason explains why not."""
    if day < term.start_date or day > term.end_date:
        return False, "This date is outside the term."
    if day.weekday() >= 5:
        return False, f"{day.strftime('%A')} is a weekend."
    event = SchoolCalendar.objects.filter(academic_session=session, date=day).first()
    if event is not None and not event.is_school_day:
        return False, f"{event.name or 'This day'} is not a school day."
    return True, ""


def _parse_date(raw):
    try:
        return datetime.datetime.strptime(raw, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _pct(present, total):
    return round(present / total * 100, 1) if total else None


def _term_json(term):
    return {"name": term.get_name_display(), "start": term.start_date.isoformat(), "end": term.end_date.isoformat()}


@never_cache
@require_GET
@api_role_required(CAN_USE_ATTENDANCE)
def overview_api(request):
    """Today's register status for every class the user may take, plus the last few school days."""
    try:
        session, term = _setup()
    except Unavailable as e:
        return _unavailable(e)

    today = timezone.localdate()
    is_school_day, reason = _day_status(session, term, today)
    arms = list(_allowed_arms(request.user))
    arm_ids = [a.id for a in arms]

    students = {
        r["class_arm"]: r["n"]
        for r in Student.objects.filter(class_arm__in=arm_ids, active=True).values("class_arm").annotate(n=Count("id"))
    }
    recorded = {
        r["student__class_arm"]: r
        for r in AttendanceRecord.objects.filter(
            student__class_arm__in=arm_ids, student__active=True, academic_term=term, date=today
        )
        .values("student__class_arm")
        .annotate(
            n=Count("id"),
            attended=Count("id", filter=Q(status__in=["present", "late"])),
            absent=Count("id", filter=Q(status="absent")),
        )
    }
    teachers = {
        ct.class_arm_id: ct.teacher.full_name
        for ct in ClassTeacher.objects.filter(class_arm__in=arm_ids, active=True).select_related("teacher__user")
    }
    classes = []
    for a in arms:
        rec = recorded.get(a.id, {})
        classes.append(
            {
                "id": a.id,
                "name": _arm_name(a),
                "students": students.get(a.id, 0),
                "recorded": rec.get("n", 0),
                "present": rec.get("attended", 0),
                "absent": rec.get("absent", 0),
                "classTeacher": teachers.get(a.id, ""),
            }
        )

    # School-wide trend: percentage present or late on each of the last 5 days that have records.
    since = today - datetime.timedelta(days=21)
    per_day = (
        AttendanceRecord.objects.filter(
            student__class_arm__in=arm_ids, student__active=True, academic_term=term, date__gte=since, date__lte=today
        )
        .values("date")
        .annotate(n=Count("id"), attended=Count("id", filter=Q(status__in=["present", "late"])))
        .order_by("date")
    )
    week = [
        {"date": r["date"].isoformat(), "label": r["date"].strftime("%a"), "value": round(r["attended"] / r["n"] * 100)}
        for r in per_day
        # a day with only a few classes marked would skew the line, so skip days with very little data
        if r["n"] > 0
    ][-5:]

    return JsonResponse(
        {
            "date": today.isoformat(),
            "isSchoolDay": is_school_day,
            "reason": reason,
            "session": session.name,
            "term": _term_json(term),
            "classes": classes,
            "week": week,
        }
    )


def _arm_or_error(request, arm_id):
    arm = ClassArm.objects.select_related("academic_class").filter(pk=arm_id).first()
    if arm is None:
        return None, JsonResponse({"error": "Class not found."}, status=404)
    if not _allowed_arms(request.user).filter(pk=arm.pk).exists():
        return None, JsonResponse({"error": f"You are not the class teacher of {_arm_name(arm)}."}, status=403)
    return arm, None


def _students_of(arm):
    return (
        Student.objects.filter(academic_class=arm.academic_class, class_arm=arm, active=True)
        .select_related("user")
        .order_by("registration_number")
    )


@never_cache
@require_http_methods(["GET", "POST"])
@api_role_required(CAN_USE_ATTENDANCE)
def register_api(request, arm_id):
    arm, error = _arm_or_error(request, arm_id)
    if error:
        return error
    try:
        session, term = _setup()
    except Unavailable as e:
        return _unavailable(e)

    if request.method == "POST":
        return _save_register(request, arm, session, term)

    day = _parse_date(request.GET.get("date")) or timezone.localdate()
    day = min(max(day, term.start_date), term.end_date)  # same clamp as the current register page
    is_school_day, reason = _day_status(session, term, day)

    students = list(_students_of(arm))
    existing = {
        r.student_id: r
        for r in AttendanceRecord.objects.filter(student__in=students, academic_session=session, academic_term=term, date=day)
    }

    def passport(s):
        try:
            return s.passport.url if s.passport else None
        except ValueError:
            return None

    teacher = ClassTeacher.objects.filter(class_arm=arm, active=True).select_related("teacher__user").first()
    return JsonResponse(
        {
            "arm": {"id": arm.id, "name": _arm_name(arm)},
            "classTeacher": teacher.teacher.full_name if teacher else "",
            "session": session.name,
            "term": _term_json(term),
            "date": day.isoformat(),
            "isSchoolDay": is_school_day,
            "reason": reason,
            "nonSchoolDates": [
                d.isoformat()
                for d in SchoolCalendar.objects.filter(academic_session=session, is_school_day=False).values_list("date", flat=True)
            ],
            "saved": bool(existing),
            "students": [
                {
                    "id": s.id,
                    "fullName": s.full_name or s.user.username,
                    "registrationNumber": s.registration_number,
                    "passport": passport(s),
                    "status": existing[s.id].status if s.id in existing else None,
                    "remark": existing[s.id].remark if s.id in existing else "",
                }
                for s in students
            ],
        }
    )


def _save_register(request, arm, session, term):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"error": "That request could not be read."}, status=400)
    day = _parse_date(body.get("date"))
    if day is None:
        return JsonResponse({"error": "Choose a date."}, status=400)
    is_school_day, reason = _day_status(session, term, day)
    if not is_school_day:
        return JsonResponse({"error": f"The register can't be saved for this date. {reason}"}, status=400)

    records = body.get("records")
    if not isinstance(records, list) or not records:
        return JsonResponse({"error": "There is nothing to save."}, status=400)

    students = {s.id: s for s in _students_of(arm)}
    cleaned = []
    for item in records:
        if not isinstance(item, dict) or item.get("student") not in students:
            return JsonResponse({"error": "The list includes a student who is not in this class. Reload the page and try again."}, status=400)
        status = item.get("status")
        if status not in STATUSES:
            return JsonResponse({"error": "Each student needs a status: present, absent, late or excused."}, status=400)
        remark = str(item.get("remark") or "").strip()
        if len(remark) > 255:
            return JsonResponse({"error": "A note is too long. Keep notes under 255 characters."}, status=400)
        cleaned.append((students[item["student"]], status, remark))

    with transaction.atomic():
        for student, status, remark in cleaned:
            AttendanceRecord.objects.update_or_create(
                student=student,
                academic_session=session,
                academic_term=term,
                date=day,
                defaults={"status": status, "remark": remark},
            )
    counts = {s: sum(1 for _, st, _ in cleaned if st == s) for s in STATUSES}
    return JsonResponse({"saved": len(cleaned), "counts": counts})


@never_cache
@require_GET
@api_role_required(CAN_USE_ATTENDANCE)
def history_api(request):
    try:
        session, _ = _setup()
    except Unavailable as e:
        return _unavailable(e)

    arms = list(_allowed_arms(request.user))
    allowed_ids = {a.id for a in arms}
    arm_param = request.GET.get("class_arm", "").strip()
    day = _parse_date(request.GET.get("date"))
    status = request.GET.get("status", "")

    if arm_param:
        if not arm_param.isdigit() or int(arm_param) not in allowed_ids:
            return JsonResponse({"error": "You can only see the classes you are class teacher of."}, status=403)
        shown = [a for a in arms if a.id == int(arm_param)]
    else:
        shown = arms
    shown_ids = [a.id for a in shown]

    base = AttendanceRecord.objects.filter(academic_session=session, student__class_arm__in=shown_ids)
    if day:
        base = base.filter(date=day)

    stats = {
        r["student__class_arm"]: r
        for r in base.values("student__class_arm").annotate(
            present=Count("id", filter=Q(status="present")),
            late=Count("id", filter=Q(status="late")),
            absent=Count("id", filter=Q(status="absent")),
            excused=Count("id", filter=Q(status="excused")),
        )
    }
    summary = []
    for a in shown:
        r = stats.get(a.id, {})
        present, late, absent, excused = (r.get(k, 0) for k in ("present", "late", "absent", "excused"))
        total = present + late + absent + excused
        summary.append(
            {
                "id": a.id,
                "name": _arm_name(a),
                "present": present,
                "late": late,
                "absent": absent,
                "excused": excused,
                "total": total,
                "percentage": _pct(present + late, total),
            }
        )

    records = base.select_related("student__user", "student__class_arm__academic_class").order_by(
        "-date", "student__registration_number"
    )
    if status in STATUSES:
        records = records.filter(status=status)

    paginator = Paginator(records, HISTORY_PAGE_SIZE)
    try:
        page = paginator.page(int(request.GET.get("page") or 1))
    except (EmptyPage, ValueError):
        page = paginator.page(paginator.num_pages)

    return JsonResponse(
        {
            "session": session.name,
            "arms": [{"id": a.id, "name": _arm_name(a)} for a in arms],
            "summary": summary,
            "records": [
                {
                    "id": r.id,
                    "date": r.date.isoformat(),
                    "studentId": r.student_id,
                    "studentName": r.student.full_name or r.student.user.username,
                    "registrationNumber": r.student.registration_number,
                    "className": _arm_name(r.student.class_arm),
                    "status": r.status,
                    "remark": r.remark,
                }
                for r in page.object_list
            ],
            "count": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,
        }
    )
