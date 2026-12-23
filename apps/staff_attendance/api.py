"""Staff clock-in. Every time is taken from the server clock.

Who can do what:
  - any active staff member (teacher, VP, accountant, admin with a staff profile) clocks themselves in/out
  - admin, super admin and vice principal see everybody and can correct a record
  - everyone else sees only their own month
"""
import datetime
import json

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.academics.models import AcademicTerm
from apps.accounts.api_permissions import api_role_required
from apps.accounts.models import User
from apps.staff.models import Staff
from core.models import SchoolCalendar

from .models import StaffAttendance
from .services import grace_minutes, late_info, record_json, school_start, staff_for, time_label

R = User.Role
LEADERS = [R.SUPER_ADMIN, R.ADMIN, R.VICE_PRINCIPAL]
ALL_STAFF = LEADERS + [R.TEACHER, R.ACCOUNTANT]


def _leader(user):
    return user.is_superuser or user.role in {str(r) for r in LEADERS}


def _body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _bad(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


def _name(staff):
    return staff.user.get_full_name().strip() or staff.user.username


def _hhmm(value):
    try:
        return datetime.datetime.strptime(str(value).strip(), "%H:%M").time()
    except ValueError:
        return None


@never_cache
@require_GET
@api_role_required(ALL_STAFF)
def today_api(request):
    now = timezone.localtime()
    today = now.date()
    staff = staff_for(request.user)
    start = school_start()

    data = {
        "date": today.isoformat(),
        "dateLabel": today.strftime("%A, %d %B %Y"),
        "now": now.strftime("%H:%M"),
        "schoolStart": start.strftime("%H:%M"),
        "schoolStartLabel": start.strftime("%I:%M %p").lstrip("0"),
        "graceMinutes": grace_minutes(),
        "isLeader": _leader(request.user),
        "canClock": staff is not None,
        "mine": None,
    }
    if staff:
        rec = StaffAttendance.objects.filter(staff=staff, date=today).first()
        data["mine"] = record_json(rec) if rec else None
        data["myName"] = _name(staff)

    if data["isLeader"]:
        records = {r.staff_id: r for r in StaffAttendance.objects.filter(date=today)}
        rows = []
        for s in Staff.objects.filter(active=True, user__is_active=True).select_related("user").order_by("user__first_name", "staff_id"):
            r = records.get(s.id)
            if not r:
                status = "not_in"
            elif r.clock_out:
                status = "out"
            else:
                status = "in"
            rows.append(
                {
                    "staffPk": s.id,
                    "staffId": s.staff_id,
                    "name": _name(s),
                    "role": s.user.get_role_display(),
                    "status": status,
                    "clockIn": time_label(r.clock_in) if r else "",
                    "clockOut": time_label(r.clock_out) if r else "",
                    "clockInTime": timezone.localtime(r.clock_in).strftime("%H:%M") if r else "",
                    "clockOutTime": timezone.localtime(r.clock_out).strftime("%H:%M") if r and r.clock_out else "",
                    "note": r.note if r else "",
                    "late": bool(r and r.is_late),
                    "minutesLate": r.minutes_late if r else 0,
                }
            )
        data["board"] = {
            "rows": rows,
            "total": len(rows),
            "here": sum(1 for x in rows if x["status"] != "not_in"),
            "late": sum(1 for x in rows if x["late"]),
            "notYet": sum(1 for x in rows if x["status"] == "not_in"),
        }
    return JsonResponse(data)


@require_POST
@api_role_required(ALL_STAFF)
def clock_in_api(request):
    staff = staff_for(request.user)
    if not staff:
        return _bad("Your account has no active staff profile, so it cannot clock in. Ask the school office.", 403)
    now = timezone.now()
    today = timezone.localtime(now).date()
    is_late, mins = late_info(now)
    try:
        with transaction.atomic():
            rec, created = StaffAttendance.objects.get_or_create(
                staff=staff, date=today, defaults={"clock_in": now, "is_late": is_late, "minutes_late": mins}
            )
    except IntegrityError:
        rec, created = StaffAttendance.objects.get(staff=staff, date=today), False
    if not created:
        return _bad(f"You already clocked in today at {time_label(rec.clock_in)}.")
    msg = f"You clocked in at {time_label(rec.clock_in)}."
    if rec.is_late:
        msg += f" That is {rec.minutes_late} minute(s) after the {school_start().strftime('%I:%M %p').lstrip('0')} start, so you are marked late."
    return JsonResponse({"message": msg, "record": record_json(rec)}, status=201)


@require_POST
@api_role_required(ALL_STAFF)
def clock_out_api(request):
    staff = staff_for(request.user)
    if not staff:
        return _bad("Your account has no active staff profile, so it cannot clock out. Ask the school office.", 403)
    today = timezone.localdate()
    with transaction.atomic():
        rec = StaffAttendance.objects.select_for_update().filter(staff=staff, date=today).first()
        if not rec:
            return _bad("You have not clocked in today, so there is nothing to clock out of. Clock in first, or ask the school office to add your time.")
        if rec.clock_out:
            return _bad(f"You already clocked out today at {time_label(rec.clock_out)}.")
        rec.clock_out = timezone.now()
        rec.save(update_fields=["clock_out", "updated_at"])
    return JsonResponse({"message": f"You clocked out at {time_label(rec.clock_out)}. Have a good evening.", "record": record_json(rec)})


def _school_days(first, last):
    """Weekdays between first and last (inclusive) that fall inside a term and are not marked non-school."""
    if last < first:
        return []
    terms = list(AcademicTerm.objects.filter(start_date__lte=last, end_date__gte=first).values_list("start_date", "end_date"))
    off = set(SchoolCalendar.objects.filter(date__range=(first, last), is_school_day=False).values_list("date", flat=True))
    days, d = [], first
    while d <= last:
        if d.weekday() < 5 and d not in off and any(a <= d <= b for a, b in terms):
            days.append(d)
        d += datetime.timedelta(days=1)
    return days


@never_cache
@require_GET
@api_role_required(ALL_STAFF)
def month_api(request):
    today = timezone.localdate()
    raw = request.GET.get("month") or today.strftime("%Y-%m")
    try:
        first = datetime.datetime.strptime(raw, "%Y-%m").date()
    except ValueError:
        return _bad("Month must look like 2026-12.")
    last = (first.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)

    leader = _leader(request.user)
    me = staff_for(request.user)
    if leader:
        staff_qs = Staff.objects.filter(active=True, user__is_active=True)
    elif me:
        staff_qs = Staff.objects.filter(pk=me.pk)
    else:
        return _bad("Your account has no staff profile, so there is no clock-in record to show.", 403)
    staff_list = list(staff_qs.select_related("user").order_by("user__first_name", "staff_id"))

    recs = {}
    for r in StaffAttendance.objects.filter(staff__in=staff_list, date__range=(first, last)):
        recs.setdefault(r.staff_id, {})[r.date] = r

    # a day only counts as a missed day once it is over; today is still open
    count_until = min(last, today - datetime.timedelta(days=1))
    month_days = _school_days(first, count_until)

    rows = []
    for s in staff_list:
        mine = recs.get(s.id, {})
        counted = [d for d in month_days if d >= s.employment_date]
        rows.append(
            {
                "staffPk": s.id,
                "staffId": s.staff_id,
                "name": _name(s),
                "present": len(mine),
                "late": sum(1 for r in mine.values() if r.is_late),
                "minutesLate": sum(r.minutes_late for r in mine.values()),
                "absent": sum(1 for d in counted if d not in mine),
                "days": [record_json(r) for r in sorted(mine.values(), key=lambda x: x.date)],
            }
        )
    return JsonResponse({"month": first.strftime("%Y-%m"), "monthLabel": first.strftime("%B %Y"), "schoolDays": len(month_days), "isLeader": leader, "rows": rows})


@require_POST
@api_role_required(LEADERS)
def fix_api(request):
    data = _body(request)
    if data is None:
        return _bad("The request could not be read. Refresh the page and try again.")
    staff = Staff.objects.filter(pk=data.get("staffPk"), active=True).select_related("user").first()
    if not staff:
        return _bad("Choose a staff member.")
    try:
        day = datetime.datetime.strptime(str(data.get("date", "")), "%Y-%m-%d").date()
    except ValueError:
        return _bad("Choose a valid date.")
    if day > timezone.localdate():
        return _bad("You cannot add a clock-in for a future date.")

    if data.get("remove"):
        deleted, _ = StaffAttendance.objects.filter(staff=staff, date=day).delete()
        return JsonResponse({"message": f"Removed the record for {_name(staff)} on {day:%d %b %Y}." if deleted else "There was no record on that day."})

    t_in = _hhmm(data.get("clockIn"))
    if not t_in:
        return _bad("Enter the clock-in time like 07:45.")
    t_out = None
    if str(data.get("clockOut") or "").strip():
        t_out = _hhmm(data.get("clockOut"))
        if not t_out:
            return _bad("Enter the clock-out time like 15:30, or leave it empty.")
        if t_out <= t_in:
            return _bad("The clock-out time must be later than the clock-in time.")

    def aware(t):
        return timezone.make_aware(datetime.datetime.combine(day, t))

    dt_in = aware(t_in)
    is_late, mins = late_info(dt_in)
    rec, created = StaffAttendance.objects.update_or_create(
        staff=staff,
        date=day,
        defaults={
            "clock_in": dt_in,
            "clock_out": aware(t_out) if t_out else None,
            "is_late": is_late,
            "minutes_late": mins,
            "note": str(data.get("note") or "").strip()[:200],
            "edited_by": request.user,
        },
    )
    return JsonResponse({"message": f"Saved the record for {_name(staff)} on {day:%d %b %Y}.", "record": record_json(rec)}, status=201 if created else 200)
