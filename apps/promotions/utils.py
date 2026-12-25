
from decimal import Decimal
from django.db.models import Sum
from apps.results.models import Result
from apps.academics.models import ClassSubject
from .models import PromotionCriteria, CoreSubjectCriterion
from apps.results.models import ResultSheet

def evaluate_student_annual_promotion(student, session, subject_results=None):
    """
    Evaluates student annual promotion status:
    - Missing term scores default to 0.00.
    - Subject Annual Average = (Term 1 + Term 2 + Term 3) / 3.
    - Evaluates against PromotionCriteria for the student's class arm.
    """
    class_arm = student.class_arm
    
    # 1. Fetch promotion criteria configured for this class arm & session
    criteria = PromotionCriteria.objects.filter(
        class_arm=class_arm,
        academic_session=session
    ).first()

    # Fallback defaults if no criteria configured yet
    min_overall_avg = criteria.minimum_overall_average if criteria else Decimal("50.0")
    min_subjects_passed = criteria.minimum_total_subjects_passed if criteria else 0
    general_pass_mark = criteria.general_subject_pass_mark if criteria else Decimal("50.0")

    # Fetch core/must-pass subject rules if criteria exists
    core_rules = {}
    if criteria:
        core_rules = {
            rule.subject_id: rule.pass_mark 
            for rule in CoreSubjectCriterion.objects.filter(promotion_criteria=criteria)
        }

    # 2. Fetch all registered subjects for this student's class
    class_subjects = ClassSubject.objects.filter(
        academic_class=class_arm.academic_class,
        active=True
    ).select_related('subject')

    # 3. Pull all results recorded for this student in the entire session
   

    

    

    sheet_ids = ResultSheet.objects.filter(
        academic_session=session,
        teacher_subject__academic_class=class_arm.academic_class,
    ).values_list("id", flat=True)

    results = (
        Result.objects.filter(
            result_sheet_id__in=sheet_ids,
            student_subject__student=student,  # this student's scores only
            student_subject__class_subject__in=class_subjects,
        )
        .select_related(
            "student_subject__class_subject__subject",
            "result_sheet__academic_term",
        )
    )




    # Map raw results per subject and term
    # Structure: { subject_id: { 'first': Decimal, 'second': Decimal, 'third': Decimal } }
    raw_scores = {}
    for res in results:
        sub_id = res.student_subject.class_subject.subject.id
        term_name = res.result_sheet.academic_term.name.lower()

        if sub_id not in raw_scores:
            raw_scores[sub_id] = {'first': Decimal("0"), 'second': Decimal("0"), 'third': Decimal("0")}

        if "first" in term_name or "1st" in term_name:
            raw_scores[sub_id]['first'] += res.score
        elif "second" in term_name or "2nd" in term_name:
            raw_scores[sub_id]['second'] += res.score
        elif "third" in term_name or "3rd" in term_name:
            raw_scores[sub_id]['third'] += res.score

    # 4. Calculate Annual Subject Averages (Zero for missing terms, divided by 3)
    subject_annual_averages = []
    passed_subjects_count = 0
    failed_reasons = []

    for cs in class_subjects:
        subject = cs.subject
        sub_id = subject.id
        
        scores = raw_scores.get(sub_id, {'first': Decimal("0"), 'second': Decimal("0"), 'third': Decimal("0")})
        
        # Rule: Missing terms count as 0, divide total by 3
        annual_subject_avg = (scores['first'] + scores['second'] + scores['third']) / Decimal("3")
        annual_subject_avg = round(annual_subject_avg, 2)
        
        subject_annual_averages.append(annual_subject_avg)

        # Determine pass mark for this specific subject
        required_pass_mark = core_rules.get(sub_id, general_pass_mark)

        if annual_subject_avg >= required_pass_mark:
            passed_subjects_count += 1
        elif sub_id in core_rules:
            # Failed a core / must-pass subject
            failed_reasons.append(
                f"Failed core subject: {subject.name} (Scored {annual_subject_avg}%, required {required_pass_mark}%)"
            )

    # 5. Compute Overall Annual Average
    if subject_annual_averages:
        overall_annual_avg = sum(subject_annual_averages) / Decimal(len(subject_annual_averages))
        overall_annual_avg = round(overall_annual_avg, 2)
    else:
        overall_annual_avg = Decimal("0.00")

    # 6. Evaluate Against Promotion Rules
    if overall_annual_avg < min_overall_avg:
        failed_reasons.append(
            f"Overall average of {overall_annual_avg}% is below required {min_overall_avg}%."
        )

    if min_subjects_passed > 0 and passed_subjects_count < min_subjects_passed:
        failed_reasons.append(
            f"Passed {passed_subjects_count} subjects, but minimum required is {min_subjects_passed}."
        )

    eligible = len(failed_reasons) == 0

    return {
        "eligible": eligible,
        "status": "PROMOTED" if eligible else "NOT PROMOTED (TO REPEAT)",
        "overall_average": overall_annual_avg,
        "passed_subjects_count": passed_subjects_count,
        "reasons": failed_reasons,
    }



