"""Scheme of work. Admins manage every subject; a teacher only the class subjects they teach."""

import json

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.staff.models import TeacherSubject

from .models import AcademicTerm, ClassSubject, SchemeOfWork, SchemeWeek

ROLES = [User.Role.TEACHER, User.Role.ADMIN, User.Role.SUPER_ADMIN]
MAX_WEEKS = 20


def _is_teacher(user):
    # Goes by the role alone: a teacher account that also has the superuser flag
    # must still see only its own subjects here.
    return user.role == User.Role.TEACHER


def _allowed(user):
    """Class subjects this user may write schemes for."""
    items = ClassSubject.objects.filter(active=True).select_related("academic_class", "subject")
    if not _is_teacher(user):
        return items
    pairs = set(
        TeacherSubject.objects.filter(teacher__user=user, teacher__active=True, active=True)
        .values_list("academic_class_id", "subject_id")
    )
    return items.filter(pk__in=[cs.pk for cs in items if (cs.academic_class_id, cs.subject_id) in pairs])


def _term_label(term):
    return f"{term.get_name_display()}, {term.academic_session}"


def _name(user):
    return (user.get_full_name() or user.username) if user else ""


@method_decorator(role_required(ROLES), name="dispatch")
class SchemeListAPIView(View):
    def get(self, request):
        terms = list(AcademicTerm.objects.select_related("academic_session").order_by("-start_date"))
        wanted = request.GET.get("term", "")
        term = next((t for t in terms if str(t.id) == wanted), None) or next(
            (t for t in terms if t.is_current and t.academic_session.is_current), terms[0] if terms else None
        )
        schemes = {
            (s.academic_class_id, s.subject_id): s
            for s in SchemeOfWork.objects.filter(term=term).select_related("updated_by").prefetch_related("weeks")
        } if term else {}

        items = []
        for cs in _allowed(request.user).order_by("academic_class__name", "subject__name"):
            scheme = schemes.get((cs.academic_class_id, cs.subject_id))
            items.append({
                "class_id": cs.academic_class_id,
                "class_name": cs.academic_class.name,
                "subject_id": cs.subject_id,
                "subject_name": cs.subject.name,
                "weeks": len(scheme.weeks.all()) if scheme else 0,
                "written": bool(scheme),
                "updated_by": _name(scheme.updated_by) if scheme else "",
            })
        return JsonResponse({
            "terms": [{"id": t.id, "label": _term_label(t)} for t in terms],
            "term_id": term.id if term else None,
            "items": items,
            "assigned_only": _is_teacher(request.user),
        })


@method_decorator(role_required(ROLES), name="dispatch")
class SchemeDetailAPIView(View):
    def _find(self, request, term_id, class_id, subject_id):
        cs = _allowed(request.user).filter(academic_class_id=class_id, subject_id=subject_id).first()
        if not cs:
            return None, None, None, JsonResponse({"error": "You do not teach this subject in this class."}, status=403)
        term = get_object_or_404(AcademicTerm.objects.select_related("academic_session"), pk=term_id)
        scheme = SchemeOfWork.objects.filter(term=term, academic_class_id=class_id, subject_id=subject_id).first()
        return cs, term, scheme, None

    def _payload(self, request, cs, term, scheme):
        return {
            "class_name": cs.academic_class.name,
            "subject_name": cs.subject.name,
            "term_label": _term_label(term),
            "exists": bool(scheme),
            "version": scheme.updated_at.isoformat() if scheme else "",
            "updated_by": _name(scheme.updated_by) if scheme else "",
            "recommended_books": scheme.recommended_books if scheme else "",
            "weeks": [
                {"topic": w.topic, "details": w.details, "objectives": w.objectives}
                for w in scheme.weeks.all()
            ] if scheme else [],
            "can_delete": bool(scheme) and not _is_teacher(request.user),
        }

    def get(self, request, term_id, class_id, subject_id):
        cs, term, scheme, error = self._find(request, term_id, class_id, subject_id)
        return error or JsonResponse(self._payload(request, cs, term, scheme))

    def post(self, request, term_id, class_id, subject_id):
        cs, term, scheme, error = self._find(request, term_id, class_id, subject_id)
        if error:
            return error
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
            books = str(data.get("recommended_books", "")).strip()
            weeks = [
                {key: str(w.get(key, "")).strip() for key in ("topic", "details", "objectives")}
                for w in data.get("weeks", [])
            ]
        except (ValueError, AttributeError, TypeError):
            return JsonResponse({"error": "The scheme could not be read. Refresh and try again."}, status=400)

        if not weeks:
            return JsonResponse({"error": "Add at least one week."}, status=400)
        if len(weeks) > MAX_WEEKS:
            return JsonResponse({"error": f"A term cannot have more than {MAX_WEEKS} weeks."}, status=400)
        for number, week in enumerate(weeks, start=1):
            if not week["topic"]:
                return JsonResponse({"error": f"Type a topic for week {number}."}, status=400)
            if len(week["topic"]) > 200:
                return JsonResponse({"error": f"The topic for week {number} is too long."}, status=400)

        # Two teachers may share a scheme: don't silently overwrite the other one's changes.
        current = scheme.updated_at.isoformat() if scheme else ""
        if data.get("version", "") != current:
            return JsonResponse(
                {"error": "Someone else saved this scheme while you were editing. Copy your changes, then reopen it."},
                status=409,
            )

        with transaction.atomic():
            if not scheme:
                scheme = SchemeOfWork(term=term, academic_class=cs.academic_class, subject=cs.subject)
            scheme.recommended_books = books
            scheme.updated_by = request.user
            scheme.save()
            scheme.weeks.all().delete()
            SchemeWeek.objects.bulk_create(
                SchemeWeek(scheme=scheme, number=n, **week) for n, week in enumerate(weeks, start=1)
            )
        return JsonResponse(self._payload(request, cs, term, scheme))

    def delete(self, request, term_id, class_id, subject_id):
        cs, term, scheme, error = self._find(request, term_id, class_id, subject_id)
        if error:
            return error
        if _is_teacher(request.user):
            return JsonResponse({"error": "Only an admin can delete a scheme."}, status=403)
        if scheme:
            scheme.delete()
        return JsonResponse({"message": "Scheme deleted."})
