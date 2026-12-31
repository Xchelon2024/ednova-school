

#results/report_utils.py
from decimal import Decimal

from apps.results.models import Result, ResultSheet
from apps.students.models import StudentSubject
from decimal import Decimal

from apps.results.models import Result, ResultSheet
from apps.results.grading import calculate_grade
from apps.promotions.utils import evaluate_student_annual_promotion
from apps.promotions.utils import evaluate_student_annual_promotion

from apps.promotions.utils import evaluate_student_annual_promotion
from apps.results.models import DomainAssessment, StudentDomainAssessment



def get_student_report_data(
    student,
    academic_session,
    academic_term,
    assessments,
):

    student_subjects = (
        StudentSubject.objects
        # Only the current class: promoted students keep their old subject links.
        .filter(student=student, class_subject__academic_class=student.academic_class)
        .order_by("class_subject__subject__name")
        .select_related(
            "class_subject__subject",
            "student__user",
        )
    )

    result_sheets = (
        ResultSheet.objects
        .filter(
            academic_session=academic_session,
            academic_term=academic_term,
            teacher_subject__academic_class=student.academic_class,
            teacher_subject__class_arm=student.class_arm,
        )
        .select_related(
            "teacher_subject__subject",
            "teacher_subject__teacher__user",
        )
    )

    rows = []

    grand_total = Decimal("0")
    subject_count = 0

    maximum_total = sum(
        Decimal(str(assessment.score))
        for assessment in assessments
    )

    for student_subject in student_subjects:

        result_sheet = result_sheets.filter(
            teacher_subject__subject=(
                student_subject.class_subject.subject
            )
        ).first()

        if not result_sheet:
            continue

        results = {
            result.assessment_id: result
            for result in Result.objects.filter(
                result_sheet=result_sheet,
                student_subject=student_subject,
            ).select_related("assessment")
        }

        scores = []
        total = Decimal("0")

        for assessment in assessments:

            result = results.get(assessment.pk)

            if result:
                value = result.score
                total += value
            else:
                value = None

            scores.append({
                "assessment": assessment,
                "value": value,
            })

        grade_data = calculate_grade(
            total,
            maximum_total,
        )

        rows.append({
            "subject": student_subject.class_subject.subject,
            "scores": scores,
            "total": total,
            "maximum": maximum_total,
            "percentage": grade_data["percentage"],
            "grade": grade_data["grade"],
            "remark": grade_data["remark"],
        })

        grand_total += total
        subject_count += 1

    average = (
        grand_total / subject_count
        if subject_count
        else Decimal("0")
    )

    average_grade = calculate_grade(
        average,
        maximum_total,
    )

    return {
        "rows": rows,
        "grand_total": grand_total,
        "subject_count": subject_count,
        "average": average,
        "average_grade": average_grade,
        "maximum_total": maximum_total,
    }

# Inside get_student_report_data or your annual report view:
def get_annual_report_context(student, academic_session):
    # Evaluate full-year promotion criteria
    promotion_eval = evaluate_student_annual_promotion(student, academic_session)
    
    return {
        # ... your existing context
        "promotion_eligible": promotion_eval["eligible"],
        "promotion_reasons": promotion_eval["reasons"],
        "annual_overall_average": promotion_eval["overall_average"],
    }



def get_annual_report_card_context(student, academic_session):
    # Retrieve promotion results
    promo_result = evaluate_student_annual_promotion(student, academic_session)
    
    context = {
        'student': student,
        'academic_session': academic_session,
        # ... your existing report variables (grades, subject totals, position) ...
        'promotion_result': promo_result,
        'subject_results': subject_results, 
    }
    return context





RATING_SCALE = [5, 4, 3, 2, 1]


def get_domain_ratings(students, session, term):
    """
    Returns {student_id: {"affective": [...], "psychomotor": [...]}}
    Each item: {"name": str, "rating": int | None}
    """
    domains = list(
        DomainAssessment.objects.filter(active=True)
        .order_by("category", "order", "name")
    )

    rating_map = {
        (sid, aid): rating
        for sid, aid, rating in StudentDomainAssessment.objects.filter(
            student__in=students,
            academic_session=session,
            academic_term=term,
        ).values_list("student_id", "assessment_id", "rating")
    }

    data = {}
    for student in students:
        entry = {"affective": [], "psychomotor": []}
        for domain in domains:
            entry[domain.category].append({
                "name": domain.name,
                "rating": rating_map.get((student.id, domain.id)),
            })
        data[student.id] = entry
    return data






