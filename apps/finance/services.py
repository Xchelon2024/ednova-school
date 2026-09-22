
from .models import ResultAccessControl
from django.db import transaction

from apps.students.models import Student

from .models import FeeStructure, Invoice, InvoiceItem
from .models import ResultAccessControl



@transaction.atomic
def generate_invoices_for_fee_structure(fee_structure):
    """
    Generate one invoice for every student in the fee structure's class.

    Existing invoices are skipped.
    """

    students = Student.objects.filter(
        class_arm__academic_class=fee_structure.academic_class,
    ).select_related(
        "user",
        "class_arm",
    )

    created_invoices = []

    for student in students:

        invoice, created = Invoice.objects.get_or_create(
            student=student,
            fee_structure=fee_structure,
            defaults={
                "invoice_number": generate_invoice_number(),
            },
        )

        if not created:
            continue

        for fee_item in fee_structure.items.all():

            InvoiceItem.objects.create(
                invoice=invoice,
                name=fee_item.name,
                amount=fee_item.amount,
            )

        created_invoices.append(invoice)

    return created_invoices


def generate_invoice_number():
    last_invoice = (
        Invoice.objects
        .order_by("-id")
        .first()
    )

    if not last_invoice:
        number = 1
    else:
        number = last_invoice.id + 1

    return f"INV-{number:05d}"







def can_access_results(student):
    control = getattr(
        student,
        "result_access_control",
        None,
    )

    if control is None:
        return True

    return not control.blocked