"""Clock-in rules in one place.

Settings (all optional, put in settings.py):
  STAFF_CLOCK_START          "07:30"  school start time, school local time
  STAFF_CLOCK_GRACE_MINUTES  10       minutes after the start time that still count as on time
Late = clocked in more than GRACE minutes after START. minutes_late is counted from START.
"""
import datetime

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone


def school_start():
    raw = str(getattr(settings, "STAFF_CLOCK_START", "07:30"))
    try:
        h, m = raw.split(":")[:2]
        return datetime.time(int(h), int(m))
    except (ValueError, TypeError):
        return datetime.time(7, 30)


def grace_minutes():
    try:
        return max(0, int(getattr(settings, "STAFF_CLOCK_GRACE_MINUTES", 10)))
    except (ValueError, TypeError):
        return 10


def late_info(clock_in):
    """(is_late, minutes_late) for an aware datetime."""
    local = timezone.localtime(clock_in)
    start = school_start()
    over = (local.hour * 60 + local.minute) - (start.hour * 60 + start.minute)
    if over > grace_minutes():
        return True, over
    return False, 0


def staff_for(user):
    """The user's active Staff profile, or None."""
    try:
        staff = user.staff_profile
    except ObjectDoesNotExist:
        return None
    return staff if staff.active and user.is_active else None


def time_label(dt):
    if not dt:
        return ""
    return timezone.localtime(dt).strftime("%I:%M %p").lstrip("0")


def record_json(rec):
    return {
        "id": rec.id,
        "date": rec.date.isoformat(),
        "clockIn": time_label(rec.clock_in),
        "clockOut": time_label(rec.clock_out),
        "clockInTime": timezone.localtime(rec.clock_in).strftime("%H:%M"),
        "clockOutTime": timezone.localtime(rec.clock_out).strftime("%H:%M") if rec.clock_out else "",
        "late": rec.is_late,
        "minutesLate": rec.minutes_late,
        "note": rec.note,
    }
