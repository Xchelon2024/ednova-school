from .models import ResultSheet


class ResultService:

    @staticmethod
    def get_or_create_sheet(
        teacher_subject,
        academic_session,
        academic_term,
    ):
        sheet, created = ResultSheet.objects.get_or_create(
            teacher_subject=teacher_subject,
            academic_session=academic_session,
            academic_term=academic_term,
        )

        return sheet