"""Messages between the school office and teachers (JSON).

  office = super admin, admin, vice principal  (they share one inbox)
  teachers can read and reply to what the office sends them, and see nothing else
"""
import json
import uuid

from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Min, Q, Subquery
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from apps.academics.models import ClassArm
from apps.accounts.api_permissions import api_role_required
from apps.accounts.models import User
from apps.staff.models import Staff

from .staff_models import StaffMessage, StaffThread

R = User.Role
OFFICE = [R.SUPER_ADMIN, R.ADMIN, R.VICE_PRINCIPAL]
OFFICE_AND_TEACHERS = OFFICE + [R.TEACHER]
MAX_SUBJECT, MAX_BODY = 200, 5000


def _is_office(user):
    return user.is_superuser or user.role in {str(r) for r in OFFICE}


def _name(user):
    return (user.get_full_name() or "").strip() or user.username


def _body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _bad(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


def _staff_id(user):
    prof = getattr(user, "staff_profile", None)
    return prof.staff_id if prof else ""


def _thread_json(t, office, user, last_body="", sent_to=0, messages=False):
    d = {
        "id": t.id,
        "subject": t.subject,
        "category": t.category,
        "categoryLabel": t.get_category_display(),
        "isClosed": t.is_closed,
        "isRead": t.is_read_by_admin if office else t.is_read_by_teacher,
        "teacher": {"id": t.teacher_id, "name": _name(t.teacher), "staffId": _staff_id(t.teacher)},
        "sentTo": sent_to,
        "lastMessage": last_body,
        "updatedAt": t.updated_at.isoformat(),
        "createdAt": t.created_at.isoformat(),
    }
    if messages:
        d["messages"] = [
            {
                "id": m.id,
                "senderName": _name(m.sender),
                "fromOffice": m.sender_id != t.teacher_id,
                "isMine": m.sender_id == user.id,
                "body": m.body,
                "createdAt": m.created_at.isoformat(),
            }
            for m in t.messages.select_related("sender")
        ]
    return d


def _arm_teachers(arm):
    """Active teachers who are class teacher of, or teach a subject in, this arm."""
    return (
        Staff.objects.filter(active=True, user__is_active=True, user__role=R.TEACHER)
        .filter(
            Q(class_teacher_assignment__class_arm=arm, class_teacher_assignment__active=True)
            | Q(subject_assignments__class_arm=arm, subject_assignments__active=True)
        )
        .select_related("user")
        .distinct()
    )


@never_cache
@require_GET
@api_role_required(OFFICE_AND_TEACHERS)
def inbox_api(request):
    user = request.user
    office = _is_office(user)
    flt = request.GET.get("filter", "all")
    q = request.GET.get("q", "").strip()

    last = Subquery(StaffMessage.objects.filter(thread=OuterRef("pk")).order_by("-created_at", "-id").values("body")[:1])
    qs = StaffThread.objects.select_related("teacher", "teacher__staff_profile").annotate(last_body=last)

    if office:
        unread = StaffThread.objects.filter(is_read_by_admin=False).count()
        # a notice sent to 40 teachers shows as ONE row; a teacher's reply to it shows as its own row
        firsts = StaffThread.objects.exclude(broadcast_id="").values("broadcast_id").annotate(m=Min("id")).values("m")
        replied = StaffMessage.objects.filter(thread=OuterRef("pk"), sender_id=OuterRef("teacher_id"))
        qs = qs.annotate(has_reply=Exists(replied))
        if not q:  # while searching, show every match instead of one row per notice
            qs = qs.filter(Q(broadcast_id="") | Q(id__in=firsts) | Q(has_reply=True))
        read_field = "is_read_by_admin"
    else:
        qs = qs.filter(teacher=user)
        unread = qs.filter(is_read_by_teacher=False).count()
        read_field = "is_read_by_teacher"

    if flt == "unread":
        qs = qs.filter(**{read_field: False})
    elif flt == "open":
        qs = qs.filter(is_closed=False)
    elif flt == "closed":
        qs = qs.filter(is_closed=True)
    if q:
        qs = qs.filter(
            Q(subject__icontains=q)
            | Q(teacher__first_name__icontains=q)
            | Q(teacher__last_name__icontains=q)
            | Q(teacher__username__icontains=q)
        )

    counts = {}
    if office:
        counts = {r["broadcast_id"]: r["n"] for r in StaffThread.objects.exclude(broadcast_id="").values("broadcast_id").annotate(n=Count("id"))}
    threads = list(qs[:300])
    payload = {
        "isOffice": office,
        "unreadCount": unread,
        "categories": [{"value": v, "label": l} for v, l in StaffThread.Category.choices],
        "threads": [
            _thread_json(t, office, user, t.last_body or "", counts.get(t.broadcast_id, 0) if (t.broadcast_id and not q and not getattr(t, "has_reply", False)) else 0)
            for t in threads
        ],
    }
    if office:
        payload["teachers"] = [
            {"id": s.user_id, "name": _name(s.user), "staffId": s.staff_id}
            for s in Staff.objects.filter(active=True, user__is_active=True, user__role=R.TEACHER).select_related("user").order_by("user__first_name", "staff_id")
        ]
        payload["classArms"] = [
            {"id": a.id, "name": f"{a.academic_class.name} {a.name}".strip()}
            for a in ClassArm.objects.select_related("academic_class").order_by("academic_class__name", "name")
        ]
    return JsonResponse(payload)


@never_cache
@require_GET
@api_role_required(OFFICE_AND_TEACHERS)
def unread_api(request):
    if _is_office(request.user):
        n = StaffThread.objects.filter(is_read_by_admin=False).count()
    else:
        n = StaffThread.objects.filter(teacher=request.user, is_read_by_teacher=False).count()
    return JsonResponse({"unread": n})


@require_POST
@api_role_required(OFFICE)
def new_api(request):
    data = _body(request)
    if data is None:
        return _bad("The request could not be read. Refresh the page and try again.")
    subject = str(data.get("subject") or "").strip()
    body = str(data.get("body") or "").strip()
    category = data.get("category")
    if category not in StaffThread.Category.values:
        category = StaffThread.Category.GENERAL
    if not subject or not body:
        return _bad("Please write both a subject and a message.")
    if len(subject) > MAX_SUBJECT:
        return _bad(f"The subject is too long. Keep it under {MAX_SUBJECT} characters.")
    if len(body) > MAX_BODY:
        return _bad(f"The message is too long. Keep it under {MAX_BODY} characters.")

    target = data.get("targetType", "teacher")
    if target == "all":
        users = [s.user for s in Staff.objects.filter(active=True, user__is_active=True, user__role=R.TEACHER).select_related("user")]
        who = "all teachers"
    elif target == "classArm":
        arm = ClassArm.objects.select_related("academic_class").filter(pk=data.get("classArmId")).first()
        if not arm:
            return _bad("Choose a class.")
        users = [s.user for s in _arm_teachers(arm)]
        who = f"the teachers of {arm.academic_class.name} {arm.name}".strip()
    elif target == "teacher":
        u = User.objects.filter(pk=data.get("teacherId"), role=R.TEACHER, is_active=True, staff_profile__active=True).first()
        if not u:
            return _bad("Choose a teacher.")
        users, who = [u], _name(u)
    else:
        return _bad("Choose who the message is for.")
    if not users:
        return _bad(f"There are no active teachers to send this to ({who}). Nothing was sent.")

    broadcast = uuid.uuid4().hex if len(users) > 1 else ""
    with transaction.atomic():
        threads = []
        for u in users:
            t = StaffThread.objects.create(
                teacher=u, subject=subject, category=category, broadcast_id=broadcast,
                is_read_by_admin=True, is_read_by_teacher=False,
            )
            StaffMessage.objects.create(thread=t, sender=request.user, body=body)
            threads.append(t)
    out = {"message": f"Sent to {who}." if len(users) == 1 else f"Sent to {len(users)} teachers ({who}).", "sentCount": len(users)}
    if len(users) == 1:
        out["thread"] = _thread_json(threads[0], True, request.user, messages=True)
    return JsonResponse(out, status=201)


@require_http_methods(["GET", "POST"])
@api_role_required(OFFICE_AND_TEACHERS)
def thread_api(request, thread_id):
    user = request.user
    office = _is_office(user)
    t = get_object_or_404(StaffThread.objects.select_related("teacher", "teacher__staff_profile"), pk=thread_id)
    if not office and t.teacher_id != user.id:
        return _bad("You do not have permission to open this conversation.", 403)

    if request.method == "GET":
        flag = "is_read_by_admin" if office else "is_read_by_teacher"
        if not getattr(t, flag):
            setattr(t, flag, True)
            t.save(update_fields=[flag])
        return JsonResponse({"thread": _thread_json(t, office, user, messages=True)})

    if t.is_closed:
        return _bad("This conversation is closed.")
    data = _body(request)
    if data is None:
        return _bad("The request could not be read. Refresh the page and try again.")
    body = str(data.get("body") or "").strip()
    if not body:
        return _bad("The reply cannot be empty.")
    if len(body) > MAX_BODY:
        return _bad(f"The reply is too long. Keep it under {MAX_BODY} characters.")
    with transaction.atomic():
        StaffMessage.objects.create(thread=t, sender=user, body=body)
        if office:
            t.is_read_by_teacher, t.is_read_by_admin = False, True
        else:
            t.is_read_by_admin, t.is_read_by_teacher = False, True
        t.save()
    return JsonResponse({"message": "Reply sent.", "thread": _thread_json(t, office, user, messages=True)})


@require_POST
@api_role_required(OFFICE)
def toggle_api(request, thread_id):
    t = get_object_or_404(StaffThread.objects.select_related("teacher", "teacher__staff_profile"), pk=thread_id)
    t.is_closed = not t.is_closed
    t.save(update_fields=["is_closed", "updated_at"])
    return JsonResponse(
        {"message": "Conversation closed." if t.is_closed else "Conversation reopened.", "thread": _thread_json(t, True, request.user, messages=True)}
    )
