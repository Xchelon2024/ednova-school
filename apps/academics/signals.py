from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.results.models import StudentSubject
from apps.students.models import Student

ClassSubject = StudentSubject._meta.get_field("class_subject").related_model


@receiver(post_save, sender=ClassSubject)
def sync_students_on_class_subject_save(sender, instance, **kwargs):
    if not getattr(instance, "active", True):
        return

    student_ids = Student.objects.filter(
        class_arm__academic_class=instance.academic_class
    ).values_list("id", flat=True)

    StudentSubject.objects.bulk_create(
        [
            StudentSubject(student_id=student_id, class_subject=instance)
            for student_id in student_ids
        ],
        ignore_conflicts=True,
    )
