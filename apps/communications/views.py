from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.academics.models import ClassArm
from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.students.models import Student
from .models import MessageThread, ThreadMessage


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.STUDENT])
def inbox(request):
    is_student = request.user.role == User.Role.STUDENT
    status_filter = request.GET.get("filter", "all")
    search_query = request.GET.get("q", "").strip()

    if is_student:
        student = get_object_or_404(Student, user=request.user)
        threads = MessageThread.objects.filter(student=student).select_related(
            "student__user", "student__class_arm__academic_class"
        )
        if status_filter == "unread":
            threads = threads.filter(is_read_by_student=False)
        elif status_filter == "open":
            threads = threads.filter(is_closed=False)
        unread_count = MessageThread.objects.filter(
            student=student, is_read_by_student=False
        ).count()
    else:
        threads = MessageThread.objects.select_related(
            "student__user", "student__class_arm__academic_class"
        )
        if status_filter == "unread":
            threads = threads.filter(is_read_by_admin=False)
        elif status_filter == "open":
            threads = threads.filter(is_closed=False)
        elif status_filter == "closed":
            threads = threads.filter(is_closed=True)

        if search_query:
            threads = threads.filter(
                Q(subject__icontains=search_query)
                | Q(student__user__first_name__icontains=search_query)
                | Q(student__user__last_name__icontains=search_query)
                | Q(student__registration_number__icontains=search_query)
            )
        unread_count = MessageThread.objects.filter(is_read_by_admin=False).count()

    context = {
        "threads": threads,
        "unread_count": unread_count,
        "status_filter": status_filter,
        "search_query": search_query,
        "categories": MessageThread.Category.choices,
        "students": (
            Student.objects.filter(active=True)
            .select_related("user", "class_arm__academic_class")
            .order_by("class_arm__academic_class__name", "user__first_name")
            if not is_student
            else None
        ),
        "class_arms": (
            ClassArm.objects.select_related("academic_class").order_by(
                "academic_class__name", "name"
            )
            if not is_student
            else None
        ),
    }
    return render(request, "communications/inbox.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.STUDENT])
@require_POST
def create_thread(request):
    subject = request.POST.get("subject", "").strip()
    category = request.POST.get("category", MessageThread.Category.GENERAL)
    body = request.POST.get("body", "").strip()

    if not subject or not body:
        messages.error(request, "Please provide both a subject and a message.")
        return redirect("communications:inbox")

    is_student = request.user.role == User.Role.STUDENT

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
        messages.success(request, "Your message has been sent to the administration.")
        return redirect("communications:thread_detail", thread_id=thread.id)

    # Admin sending to either a single student or an entire class arm
    target_type = request.POST.get("target_type", "student")

    if target_type == "class_arm":
        class_arm_id = request.POST.get("class_arm_id")
        class_arm = get_object_or_404(
            ClassArm.objects.select_related("academic_class"), pk=class_arm_id
        )
        students = list(Student.objects.filter(class_arm=class_arm, active=True))
        if not students:
            messages.warning(request, "No active students found in that class arm.")
            return redirect("communications:inbox")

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
        messages.success(
            request,
            f"Sent notice to {len(students)} student(s) in {class_arm.academic_class.name} {class_arm.name}.",
        )
        return redirect("communications:inbox")

    student_id = request.POST.get("student_id")
    student = get_object_or_404(Student, pk=student_id)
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
    messages.success(request, f"Message sent to {student.user.get_full_name()}.")
    return redirect("communications:thread_detail", thread_id=thread.id)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.STUDENT])
def thread_detail(request, thread_id):
    thread = get_object_or_404(
        MessageThread.objects.select_related(
            "student__user", "student__class_arm__academic_class"
        ),
        pk=thread_id,
    )
    is_student = request.user.role == User.Role.STUDENT

    if is_student and thread.student.user_id != request.user.id:
        messages.error(request, "You do not have permission to view this conversation.")
        return redirect("communications:inbox")

    # Mark read for current viewer
    if is_student and not thread.is_read_by_student:
        thread.is_read_by_student = True
        thread.save(update_fields=["is_read_by_student"])
    elif not is_student and not thread.is_read_by_admin:
        thread.is_read_by_admin = True
        thread.save(update_fields=["is_read_by_admin"])

    if request.method == "POST":
        body = request.POST.get("body", "").strip()
        if thread.is_closed:
            messages.warning(request, "This conversation is closed.")
        elif body:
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
            messages.success(request, "Reply sent.")
        return redirect("communications:thread_detail", thread_id=thread.id)

    return render(
        request,
        "communications/thread_detail.html",
        {
            "thread": thread,
            "thread_messages": thread.messages.select_related("sender"),
        },
    )


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN])
@require_POST
def toggle_thread_status(request, thread_id):
    thread = get_object_or_404(MessageThread, pk=thread_id)
    thread.is_closed = not thread.is_closed
    thread.save(update_fields=["is_closed"])
    state = "closed" if thread.is_closed else "reopened"
    messages.info(request, f"Thread has been {state}.")
    return redirect("communications:thread_detail", thread_id=thread.id)