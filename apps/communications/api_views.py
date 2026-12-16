import json

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.academics.models import ClassArm
from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.students.models import Student

from .models import MessageThread, ThreadMessage


def _is_student(user):
    return getattr(user, "role", None) == User.Role.STUDENT


def _student_display_name(student):
    user = getattr(student, "user", None)
    if user:
        full = user.get_full_name().strip()
        return full or user.username or str(student)
    return str(student)


def _user_display_name(user):
    if not user:
        return "System"
    full = user.get_full_name().strip()
    return full or getattr(user, "username", str(user))


def _serialize_thread(thread, is_student, include_messages=False):
    student = thread.student
    arm = getattr(student, "class_arm", None)
    acad_class = getattr(arm, "academic_class", None) if arm else None
    class_label = (
        f"{acad_class.name} {arm.name}".strip()
        if acad_class and arm
        else (str(arm) if arm else "")
    )
    last_msg = thread.messages.order_by("-created_at").first()

    data = {
        "id": thread.id,
        "subject": thread.subject,
        "category": thread.category,
        "category_label": thread.get_category_display(),
        "is_closed": thread.is_closed,
        "is_read": thread.is_read_by_student if is_student else thread.is_read_by_admin,
        "is_read_by_admin": thread.is_read_by_admin,
        "is_read_by_student": thread.is_read_by_student,
        "student": {
            "id": student.id,
            "name": _student_display_name(student),
            "registration_number": getattr(student, "registration_number", "") or "",
            "class_label": class_label,
        },
        "last_message": last_msg.body if last_msg else "",
        "created_at": thread.created_at.isoformat() if thread.created_at else None,
        "updated_at": thread.updated_at.isoformat() if thread.updated_at else None,
    }

    if include_messages:
        data["messages"] = [
            {
                "id": m.id,
                "sender_id": m.sender_id,
                "sender_name": _user_display_name(m.sender),
                "sender_role": getattr(m.sender, "role", ""),
                "is_mine": m.sender_id == thread.student.user_id if is_student else (m.sender_id != thread.student.user_id),
                "body": m.body,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in thread.messages.select_related("sender").order_by("created_at")
        ]

    return data


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.STUDENT]),
    name="dispatch",
)
class InboxAPIView(View):
    def get(self, request):
        is_student = _is_student(request.user)
        status_filter = request.GET.get("filter", "all")
        search_query = request.GET.get("q", "").strip()

        if is_student:
            student = get_object_or_404(Student, user=request.user)
            base_qs = MessageThread.objects.filter(student=student)
            unread_count = base_qs.filter(is_read_by_student=False).count()
            qs = base_qs.select_related("student__user", "student__class_arm__academic_class")
            if status_filter == "unread":
                qs = qs.filter(is_read_by_student=False)
            elif status_filter == "open":
                qs = qs.filter(is_closed=False)
            elif status_filter == "closed":
                qs = qs.filter(is_closed=True)
        else:
            base_qs = MessageThread.objects.all()
            unread_count = base_qs.filter(is_read_by_admin=False).count()
            qs = base_qs.select_related("student__user", "student__class_arm__academic_class")
            if status_filter == "unread":
                qs = qs.filter(is_read_by_admin=False)
            elif status_filter == "open":
                qs = qs.filter(is_closed=False)
            elif status_filter == "closed":
                qs = qs.filter(is_closed=True)

        if search_query:
            qs = qs.filter(
                Q(subject__icontains=search_query)
                | Q(student__user__first_name__icontains=search_query)
                | Q(student__user__last_name__icontains=search_query)
                | Q(student__registration_number__icontains=search_query)
            )

        payload = {
            "is_student": is_student,
            "unread_count": unread_count,
            "categories": [
                {"value": k, "label": v} for k, v in MessageThread.Category.choices
            ],
            "threads": [_serialize_thread(t, is_student) for t in qs],
        }

        if not is_student:
            students = (
                Student.objects.filter(active=True)
                .select_related("user", "class_arm__academic_class")
                .order_by("class_arm__academic_class__name", "user__first_name")
            )
            arms = ClassArm.objects.select_related("academic_class").order_by(
                "academic_class__name", "name"
            )
            payload["students"] = [
                {
                    "id": s.id,
                    "name": _student_display_name(s),
                    "registration_number": getattr(s, "registration_number", "") or "",
                    "class_label": (
                        f"{s.class_arm.academic_class.name} {s.class_arm.name}"
                        if s.class_arm and s.class_arm.academic_class
                        else ""
                    ),
                }
                for s in students
            ]
            payload["class_arms"] = [
                {
                    "id": a.id,
                    "name": f"{a.academic_class.name} {a.name}".strip()
                    if a.academic_class
                    else a.name,
                }
                for a in arms
            ]

        return JsonResponse(payload)


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.STUDENT]),
    name="dispatch",
)
class CreateThreadAPIView(View):
    def post(self, request):
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        subject = (data.get("subject") or "").strip()
        category = data.get("category") or MessageThread.Category.GENERAL
        body = (data.get("body") or "").strip()

        if category not in MessageThread.Category.values:
            category = MessageThread.Category.GENERAL

        if not subject or not body:
            return JsonResponse(
                {"error": "Please provide both a subject and a message."},
                status=400,
            )

        is_student = _is_student(request.user)

        if is_student:
            student = get_object_or_404(Student, user=request.user)
            with transaction.atomic():
                thread = MessageThread.objects.create(
                    student=student,
                    subject=subject,
                    category=category,
                    is_read_by_admin=False,
                    is_read_by_student=True,
                )
                ThreadMessage.objects.create(
                    thread=thread,
                    sender=request.user,
                    body=body,
                )
            return JsonResponse(
                {
                    "message": "Your message has been sent to the administration.",
                    "thread": _serialize_thread(thread, True, include_messages=True),
                },
                status=201,
            )

        target_type = data.get("target_type", "student")
        if target_type == "class_arm":
            class_arm_id = data.get("class_arm_id")
            class_arm = get_object_or_404(
                ClassArm.objects.select_related("academic_class"), pk=class_arm_id
            )
            students = list(Student.objects.filter(class_arm=class_arm, active=True))
            if not students:
                return JsonResponse(
                    {"error": "No active students found in that class arm."},
                    status=400,
                )

            with transaction.atomic():
                for student in students:
                    thread = MessageThread.objects.create(
                        student=student,
                        subject=subject,
                        category=category,
                        is_read_by_admin=True,
                        is_read_by_student=False,
                    )
                    ThreadMessage.objects.create(
                        thread=thread,
                        sender=request.user,
                        body=body,
                    )

            arm_label = (
                f"{class_arm.academic_class.name} {class_arm.name}".strip()
                if class_arm.academic_class
                else str(class_arm)
            )
            return JsonResponse(
                {
                    "message": f"Sent notice to {len(students)} student(s) in {arm_label}.",
                    "sent_count": len(students),
                },
                status=201,
            )

        student_id = data.get("student_id")
        student = get_object_or_404(Student.objects.select_related("user"), pk=student_id)
        with transaction.atomic():
            thread = MessageThread.objects.create(
                student=student,
                subject=subject,
                category=category,
                is_read_by_admin=True,
                is_read_by_student=False,
            )
            ThreadMessage.objects.create(
                thread=thread,
                sender=request.user,
                body=body,
            )

        return JsonResponse(
            {
                "message": f"Message sent to {_student_display_name(student)}.",
                "thread": _serialize_thread(thread, False, include_messages=True),
            },
            status=201,
        )


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.STUDENT]),
    name="dispatch",
)
class ThreadDetailAPIView(View):
    def get(self, request, thread_id):
        thread = get_object_or_404(
            MessageThread.objects.select_related(
                "student__user", "student__class_arm__academic_class"
            ),
            pk=thread_id,
        )
        is_student = _is_student(request.user)

        if is_student and thread.student.user_id != request.user.id:
            return JsonResponse(
                {"error": "You do not have permission to view this conversation."},
                status=403,
            )

        if is_student and not thread.is_read_by_student:
            thread.is_read_by_student = True
            thread.save(update_fields=["is_read_by_student"])
        elif not is_student and not thread.is_read_by_admin:
            thread.is_read_by_admin = True
            thread.save(update_fields=["is_read_by_admin"])

        return JsonResponse(
            {"thread": _serialize_thread(thread, is_student, include_messages=True)}
        )

    def post(self, request, thread_id):
        thread = get_object_or_404(
            MessageThread.objects.select_related(
                "student__user", "student__class_arm__academic_class"
            ),
            pk=thread_id,
        )
        is_student = _is_student(request.user)

        if is_student and thread.student.user_id != request.user.id:
            return JsonResponse(
                {"error": "You do not have permission to reply to this conversation."},
                status=403,
            )

        if thread.is_closed:
            return JsonResponse({"error": "This conversation is closed."}, status=400)

        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)

        body = (data.get("body") or "").strip()
        if not body:
            return JsonResponse({"error": "Reply message cannot be empty."}, status=400)

        with transaction.atomic():
            ThreadMessage.objects.create(
                thread=thread,
                sender=request.user,
                body=body,
            )
            if is_student:
                thread.is_read_by_admin = False
                thread.is_read_by_student = True
            else:
                thread.is_read_by_student = False
                thread.is_read_by_admin = True
            thread.save()

        return JsonResponse(
            {
                "message": "Reply sent.",
                "thread": _serialize_thread(thread, is_student, include_messages=True),
            }
        )


@method_decorator(
    role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]),
    name="dispatch",
)
class ToggleThreadStatusAPIView(View):
    def post(self, request, thread_id):
        thread = get_object_or_404(
            MessageThread.objects.select_related(
                "student__user", "student__class_arm__academic_class"
            ),
            pk=thread_id,
        )
        thread.is_closed = not thread.is_closed
        thread.save(update_fields=["is_closed"])
        state = "closed" if thread.is_closed else "reopened"
        return JsonResponse(
            {
                "message": f"Thread has been {state}.",
                "is_closed": thread.is_closed,
                "thread": _serialize_thread(thread, False, include_messages=True),
            }
        )