import json

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from core.choices import SubjectCategory

from .models import (
    AcademicClass,
    AcademicSession,
    AcademicTerm,
    ClassArm,
    ClassSubject,
    Subject,
)

from datetime import date, datetime




def _fmt_date(val):
    if not val:
        return ""
    if isinstance(val, (date, datetime)):
        return val.date().isoformat() if isinstance(val, datetime) else val.isoformat()
    return str(val)[:10]


def _parse_json(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse({"error": "Invalid JSON payload."}, status=400)


def _is_admin(user):
    return user.role in (User.Role.ADMIN, User.Role.SUPER_ADMIN)


def _serialize_session(s):
    return {
        "id": s.id,
        "name": s.name,
        "start_date": _fmt_date(s.start_date),
        "end_date": _fmt_date(s.end_date),
        "is_current": s.is_current,
    }


def _serialize_term(t):
    return {
        "id": t.id,
        "academic_session_id": t.academic_session_id,
        "session_name": str(t.academic_session),
        "name": t.name,
        "display_name": t.get_name_display(),
        "start_date": _fmt_date(t.start_date),
        "end_date": _fmt_date(t.end_date),
        "is_current": t.is_current,
    }


def _serialize_class(c):
    return {
        "id": c.id,
        "name": c.name,
        "description": c.description,
    }


def _serialize_arm(a):
    return {
        "id": a.id,
        "academic_class_id": a.academic_class_id,
        "academic_class_name": str(a.academic_class),
        "name": a.name,
        "label": str(a),
    }


def _serialize_subject(sub):
    return {
        "id": sub.id,
        "name": sub.name,
        "code": sub.code,
        "category": sub.category,
        "category_label": sub.get_category_display(),
        "description": sub.description,
    }


def _serialize_class_subject(cs):
    return {
        "id": cs.id,
        "academic_class_id": cs.academic_class_id,
        "academic_class_name": str(cs.academic_class),
        "subject_id": cs.subject_id,
        "subject_name": cs.subject.name,
        "subject_code": cs.subject.code,
        "is_compulsory": cs.is_compulsory,
        "active": cs.active,
    }


@method_decorator(login_required, name="dispatch")
class AcademicsOverviewAPIView(View):
    def get(self, request):
        sessions = list(AcademicSession.objects.all())
        terms = list(AcademicTerm.objects.select_related("academic_session").all())
        classes = list(AcademicClass.objects.all())
        arms = list(ClassArm.objects.select_related("academic_class").all())
        subjects = list(Subject.objects.all())

        cs_qs = ClassSubject.objects.select_related(
            "academic_class", "subject"
        ).order_by("academic_class__name", "subject__name")

        search = request.GET.get("search", "").strip()
        if search:
            cs_qs = cs_qs.filter(
                Q(academic_class__name__icontains=search)
                | Q(subject__name__icontains=search)
                | Q(subject__code__icontains=search)
            )

        academic_class_id = request.GET.get("academic_class", "").strip()
        if academic_class_id:
            cs_qs = cs_qs.filter(academic_class_id=academic_class_id)

        is_compulsory = request.GET.get("is_compulsory", "").strip()
        if is_compulsory in ("true", "false"):
            cs_qs = cs_qs.filter(is_compulsory=(is_compulsory == "true"))

        active = request.GET.get("active", "").strip()
        if active in ("true", "false"):
            cs_qs = cs_qs.filter(active=(active == "true"))

        return JsonResponse({
            "can_manage": _is_admin(request.user),
            "term_choices": [{"value": v, "label": l} for v, l in AcademicTerm.TERM_CHOICES],
            "category_choices": [
                {"value": v, "label": l} for v, l in SubjectCategory.choices
            ],
            "sessions": [_serialize_session(s) for s in sessions],
            "terms": [_serialize_term(t) for t in terms],
            "classes": [_serialize_class(c) for c in classes],
            "arms": [_serialize_arm(a) for a in arms],
            "subjects": [_serialize_subject(sub) for sub in subjects],
            "class_subjects": [_serialize_class_subject(cs) for cs in cs_qs],
        })


# --- Sessions ---


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class SessionListCreateAPIView(View):
    def post(self, request):
        data, err = _parse_json(request)
        if err:
            return err
        name = (data.get("name") or "").strip()
        start_date = (data.get("start_date") or "").strip()
        end_date = (data.get("end_date") or "").strip()
        if not name or not start_date or not end_date:
            return JsonResponse(
                {"error": "Name, start date, and end date are required."}, status=400
            )
        if AcademicSession.objects.filter(name=name).exists():
            return JsonResponse(
                {"error": "An academic session with this name already exists."},
                status=400,
            )
        obj = AcademicSession.objects.create(
            name=name,
            start_date=start_date,
            end_date=end_date,
            is_current=bool(data.get("is_current", False)),
        )
        return JsonResponse(
            {"message": "Academic Session created successfully.", "session": _serialize_session(obj)},
            status=201,
        )


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class SessionDetailAPIView(View):
    def post(self, request, pk):
        obj = get_object_or_404(AcademicSession, pk=pk)
        data, err = _parse_json(request)
        if err:
            return err
        if "name" in data and str(data["name"]).strip():
            obj.name = str(data["name"]).strip()
        if data.get("start_date"):
            obj.start_date = str(data["start_date"]).strip()
        if data.get("end_date"):
            obj.end_date = str(data["end_date"]).strip()
        if "is_current" in data:
            obj.is_current = bool(data["is_current"])
        obj.save()
        return JsonResponse(
            {"message": "Academic Session updated successfully.", "session": _serialize_session(obj)}
        )


# --- Terms ---


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class TermListCreateAPIView(View):
    def post(self, request):
        data, err = _parse_json(request)
        if err:
            return err
        session_id = data.get("academic_session_id")
        name = (data.get("name") or "").strip()
        start_date = (data.get("start_date") or "").strip()
        end_date = (data.get("end_date") or "").strip()
        if not session_id or not name or not start_date or not end_date:
            return JsonResponse(
                {"error": "Session, term name, start date, and end date are required."},
                status=400,
            )
        session = get_object_or_404(AcademicSession, pk=session_id)
        if AcademicTerm.objects.filter(academic_session=session, name=name).exists():
            return JsonResponse(
                {"error": "This term already exists for the selected session."},
                status=400,
            )
        obj = AcademicTerm.objects.create(
            academic_session=session,
            name=name,
            start_date=start_date,
            end_date=end_date,
            is_current=bool(data.get("is_current", False)),
        )
        return JsonResponse(
            {"message": "Academic Term created successfully.", "term": _serialize_term(obj)},
            status=201,
        )


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class TermDetailAPIView(View):
    def post(self, request, pk):
        obj = get_object_or_404(AcademicTerm, pk=pk)
        data, err = _parse_json(request)
        if err:
            return err
        if data.get("academic_session_id"):
            obj.academic_session = get_object_or_404(
                AcademicSession, pk=data["academic_session_id"]
            )
        if data.get("name"):
            obj.name = str(data["name"]).strip()
        if data.get("start_date"):
            obj.start_date = str(data["start_date"]).strip()
        if data.get("end_date"):
            obj.end_date = str(data["end_date"]).strip()
        if "is_current" in data:
            obj.is_current = bool(data["is_current"])
        obj.save()
        return JsonResponse(
            {"message": "Academic Term updated successfully.", "term": _serialize_term(obj)}
        )


# --- Academic Classes ---


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class ClassListCreateAPIView(View):
    def post(self, request):
        data, err = _parse_json(request)
        if err:
            return err
        name = (data.get("name") or "").strip()
        if not name:
            return JsonResponse({"error": "Class name is required."}, status=400)
        if AcademicClass.objects.filter(name=name).exists():
            return JsonResponse(
                {"error": "An academic class with this name already exists."}, status=400
            )
        obj = AcademicClass.objects.create(
            name=name,
            description=(data.get("description") or "").strip(),
        )
        return JsonResponse(
            {"message": "Academic Class created successfully.", "academic_class": _serialize_class(obj)},
            status=201,
        )


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class ClassDetailAPIView(View):
    def post(self, request, pk):
        obj = get_object_or_404(AcademicClass, pk=pk)
        data, err = _parse_json(request)
        if err:
            return err
        if "name" in data and str(data["name"]).strip():
            obj.name = str(data["name"]).strip()
        if "description" in data:
            obj.description = str(data["description"] or "").strip()
        obj.save()
        return JsonResponse(
            {"message": "Academic Class updated successfully.", "academic_class": _serialize_class(obj)}
        )


# --- Class Arms ---


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class ClassArmListCreateAPIView(View):
    def post(self, request):
        data, err = _parse_json(request)
        if err:
            return err
        class_id = data.get("academic_class_id")
        name = (data.get("name") or "").strip()
        if not class_id or not name:
            return JsonResponse(
                {"error": "Academic class and arm name are required."}, status=400
            )
        academic_class = get_object_or_404(AcademicClass, pk=class_id)
        if ClassArm.objects.filter(academic_class=academic_class, name=name).exists():
            return JsonResponse(
                {"error": "This arm already exists for the selected class."}, status=400
            )
        obj = ClassArm.objects.create(academic_class=academic_class, name=name)
        return JsonResponse(
            {"message": "Class Arm created successfully.", "arm": _serialize_arm(obj)},
            status=201,
        )


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class ClassArmDetailAPIView(View):
    def post(self, request, pk):
        obj = get_object_or_404(ClassArm, pk=pk)
        data, err = _parse_json(request)
        if err:
            return err
        if data.get("academic_class_id"):
            obj.academic_class = get_object_or_404(
                AcademicClass, pk=data["academic_class_id"]
            )
        if "name" in data and str(data["name"]).strip():
            obj.name = str(data["name"]).strip()
        obj.save()
        return JsonResponse(
            {"message": "Class Arm updated successfully.", "arm": _serialize_arm(obj)}
        )


# --- Subjects ---


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class SubjectListCreateAPIView(View):
    def post(self, request):
        data, err = _parse_json(request)
        if err:
            return err
        name = (data.get("name") or "").strip()
        code = (data.get("code") or "").strip()
        if not name or not code:
            return JsonResponse({"error": "Subject name and code are required."}, status=400)
        if Subject.objects.filter(name=name).exists() or Subject.objects.filter(code=code).exists():
            return JsonResponse(
                {"error": "A subject with this name or code already exists."}, status=400
            )
        category = data.get("category") or SubjectCategory.CORE
        obj = Subject.objects.create(
            name=name,
            code=code,
            category=category,
            description=(data.get("description") or "").strip(),
        )
        return JsonResponse(
            {"message": "Subject created successfully.", "subject": _serialize_subject(obj)},
            status=201,
        )


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class SubjectDetailAPIView(View):
    def post(self, request, pk):
        obj = get_object_or_404(Subject, pk=pk)
        data, err = _parse_json(request)
        if err:
            return err
        if "name" in data and str(data["name"]).strip():
            obj.name = str(data["name"]).strip()
        if "code" in data and str(data["code"]).strip():
            obj.code = str(data["code"]).strip()
        if data.get("category"):
            obj.category = data["category"]
        if "description" in data:
            obj.description = str(data["description"] or "").strip()
        obj.save()
        return JsonResponse(
            {"message": "Subject updated successfully.", "subject": _serialize_subject(obj)}
        )


# --- Class Subjects ---


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class ClassSubjectBulkCreateAPIView(View):
    def post(self, request):
        data, err = _parse_json(request)
        if err:
            return err
        class_id = data.get("academic_class_id")
        subject_ids = data.get("subject_ids") or []
        is_compulsory = bool(data.get("is_compulsory", True))
        active = bool(data.get("active", True))

        if not class_id or not subject_ids:
            return JsonResponse(
                {"error": "Select an academic class and at least one subject."},
                status=400,
            )

        academic_class = get_object_or_404(AcademicClass, pk=class_id)
        existing_ids = set(
            ClassSubject.objects.filter(academic_class=academic_class).values_list(
                "subject_id", flat=True
            )
        )

        created_items = []
        skipped_count = 0
        for raw_id in subject_ids:
            sub_id = int(raw_id)
            if sub_id in existing_ids:
                skipped_count += 1
                continue
            subject = Subject.objects.filter(pk=sub_id).first()
            if subject:
                created_items.append(
                    ClassSubject(
                        academic_class=academic_class,
                        subject=subject,
                        is_compulsory=is_compulsory,
                        active=active,
                    )
                )

        if created_items:
            ClassSubject.objects.bulk_create(created_items)

        msg = f"Assigned {len(created_items)} subject(s) to {academic_class.name}."
        if skipped_count:
            msg += f" ({skipped_count} already assigned and skipped.)"

        return JsonResponse(
            {"message": msg, "created_count": len(created_items), "skipped_count": skipped_count},
            status=201,
        )


@method_decorator(role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN]), name="dispatch")
class ClassSubjectDetailAPIView(View):
    def post(self, request, pk):
        obj = get_object_or_404(ClassSubject, pk=pk)
        data, err = _parse_json(request)
        if err:
            return err
        if "is_compulsory" in data:
            obj.is_compulsory = bool(data["is_compulsory"])
        if "active" in data:
            obj.active = bool(data["active"])
        obj.save()
        return JsonResponse(
            {
                "message": "Class subject assignment updated.",
                "class_subject": _serialize_class_subject(obj),
            }
        )

    def delete(self, request, pk):
        obj = get_object_or_404(ClassSubject, pk=pk)
        obj.delete()
        return JsonResponse({"message": "Class subject assignment removed."})