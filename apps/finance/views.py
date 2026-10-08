from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.decorators import role_required
from apps.accounts.models import User
from apps.academics.models import AcademicClass, AcademicSession, AcademicTerm
from apps.students.models import Student

from .models import (
    FeeItem,
    FeeStructure,
    Invoice,
    InvoiceItem,
    Payment,
    Receipt,
    ResultAccessControl,
)
from .services import generate_invoices_for_fee_structure


# -----------------------------------------------------------------------------
# HELPER UTILITIES
# -----------------------------------------------------------------------------


def get_active_session():
    """Helper to retrieve active AcademicSession."""
    if hasattr(AcademicSession, "is_active"):
        return AcademicSession.objects.filter(is_active=True).first()
    return AcademicSession.objects.filter(is_current=True).first()


def get_active_term(academic_session):
    """Helper to retrieve active AcademicTerm for a session."""
    if not academic_session:
        return None
    if hasattr(AcademicTerm, "is_active"):
        term = AcademicTerm.objects.filter(
            academic_session=academic_session, is_active=True
        ).first()
    else:
        term = AcademicTerm.objects.filter(
            academic_session=academic_session, is_current=True
        ).first()
    return term or AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date").first()


# -----------------------------------------------------------------------------
# FINANCIAL DASHBOARD & OVERVIEW (ADMIN / ACCOUNTANT ONLY)
# -----------------------------------------------------------------------------


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.ACCOUNTANT])
def finance_dashboard(request):
    academic_session = get_active_session()

    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("dashboard")

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by(
        "start_date"
    )

    selected_term_id = request.GET.get("term")
    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm,
            pk=selected_term_id,
            academic_session=academic_session,
        )
    else:
        selected_term = (
            AcademicTerm.objects.filter(
                academic_session=academic_session, is_current=True
            ).first()
            or terms.first()
        )

    invoices = Invoice.objects.filter(
        fee_structure__academic_session=academic_session,
    ).prefetch_related("items", "payments")

    if selected_term:
        invoices = invoices.filter(fee_structure__academic_term=selected_term)

    total_billed = Decimal("0")
    total_collected = Decimal("0")
    additional_charges = Decimal("0")

    for invoice in invoices:
        total_billed += invoice.total_amount
        total_collected += invoice.amount_paid
        additional_charges += sum(
            item.amount
            for item in invoice.items.all()
            if item.category == "additional"
        )

    outstanding = total_billed - total_collected

    invoice_count = invoices.count()
    paid_count = invoices.filter(status="paid").count()
    partial_count = invoices.filter(status="partial").count()
    unpaid_count = invoices.filter(status="unpaid").count()

    student_ids = set(invoices.values_list("student_id", flat=True))
    students_billed = len(student_ids)

    students_owing = len(
        {invoice.student_id for invoice in invoices if invoice.balance > 0}
    )
    students_paid = len(
        {invoice.student_id for invoice in invoices if invoice.status == "paid"}
    )

    collection_rate = (
        (total_collected / total_billed) * 100
        if total_billed > 0
        else Decimal("0")
    )

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,
        "total_billed": total_billed,
        "total_collected": total_collected,
        "outstanding": outstanding,
        "additional_charges": additional_charges,
        "collection_rate": round(collection_rate, 2),
        "invoice_count": invoice_count,
        "paid_count": paid_count,
        "partial_count": partial_count,
        "unpaid_count": unpaid_count,
        "students_billed": students_billed,
        "students_owing": students_owing,
        "students_paid": students_paid,
    }

    return render(request, "finance/dashboard.html", context)


# -----------------------------------------------------------------------------
# FEE STRUCTURE MANAGEMENT (ADMIN / ACCOUNTANT ONLY)
# -----------------------------------------------------------------------------


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.ACCOUNTANT])
def fee_structure_list(request):
    from_student = request.GET.get("from") == "student"
    academic_session = get_active_session()

    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("dashboard")

    fee_structures = (
        FeeStructure.objects.filter(academic_session=academic_session)
        .select_related("academic_term", "academic_class")
        .prefetch_related("items")
        .order_by("academic_term__start_date", "academic_class__name")
    )

    context = {
        "academic_session": academic_session,
        "fee_structures": fee_structures,
        "from_student": from_student,
    }

    return render(request, "finance/fee_structures.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.ACCOUNTANT])
def create_fee_structure(request):
    academic_session = get_active_session()

    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("dashboard")

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by(
        "start_date"
    )
    classes = AcademicClass.objects.all().order_by("name")

    if request.method == "POST":
        term_id = request.POST.get("academic_term")
        class_id = request.POST.get("academic_class")
        name = request.POST.get("name", "").strip()

        if not term_id or not class_id or not name:
            messages.error(request, "Please complete all required fields.")
            return redirect("finance:create_fee_structure")

        academic_term = get_object_or_404(
            AcademicTerm, pk=term_id, academic_session=academic_session
        )
        academic_class = get_object_or_404(AcademicClass, pk=class_id)

        with transaction.atomic():
            fee_structure = FeeStructure.objects.create(
                academic_session=academic_session,
                academic_term=academic_term,
                academic_class=academic_class,
                name=name,
            )

            item_names = request.POST.getlist("item_name")
            item_amounts = request.POST.getlist("item_amount")

            for item_name, item_amount in zip(item_names, item_amounts):
                item_name = item_name.strip()
                if not item_name or not item_amount:
                    continue

                try:
                    amount = Decimal(item_amount)
                except (TypeError, ValueError, ArithmeticError):
                    continue

                if amount <= 0:
                    continue

                FeeItem.objects.create(
                    fee_structure=fee_structure,
                    name=item_name,
                    amount=amount,
                )

        messages.success(request, "Fee structure created successfully.")
        return redirect(
            "finance:fee_structure_detail",
            fee_structure_id=fee_structure.id,
        )

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "classes": classes,
    }

    return render(request, "finance/create_fee_structure.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.ACCOUNTANT])
def fee_structure_detail(request, fee_structure_id):
    fee_structure = get_object_or_404(
        FeeStructure.objects.select_related(
            "academic_session", "academic_term", "academic_class"
        ).prefetch_related("items", "invoices"),
        pk=fee_structure_id,
    )

    items = fee_structure.items.all()
    total = sum(item.amount for item in items)

    student_count = Student.objects.filter(
        class_arm__academic_class=fee_structure.academic_class,
        active=True,
    ).count()

    invoice_count = fee_structure.invoices.count()
    from_student = request.GET.get("from") == "student"

    context = {
        "fee_structure": fee_structure,
        "items": items,
        "total": total,
        "student_count": student_count,
        "invoice_count": invoice_count,
        "from_student": from_student,
    }

    return render(request, "finance/fee_structure_detail.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.ACCOUNTANT])
def generate_invoices(request, fee_structure_id):
    fee_structure = get_object_or_404(
        FeeStructure.objects.select_related(
            "academic_session", "academic_term", "academic_class"
        ).prefetch_related("items"),
        pk=fee_structure_id,
    )

    students = Student.objects.filter(
        class_arm__academic_class=fee_structure.academic_class,
        active=True,
    )

    existing_count = Invoice.objects.filter(
        fee_structure=fee_structure,
    ).count()

    student_count = students.count()
    new_count = max(student_count - existing_count, 0)

    if request.method == "POST":
        created_invoices = generate_invoices_for_fee_structure(fee_structure)
        messages.success(
            request,
            f"{len(created_invoices)} invoice(s) generated successfully.",
        )
        return redirect(
            "finance:fee_structure_detail",
            fee_structure_id=fee_structure.id,
        )

    context = {
        "fee_structure": fee_structure,
        "student_count": student_count,
        "existing_count": existing_count,
        "new_count": new_count,
    }

    return render(request, "finance/generate_invoices.html", context)


# -----------------------------------------------------------------------------
# INVOICE & PAYMENT MANAGEMENT
# -----------------------------------------------------------------------------


@login_required
def invoice_list(request):
    academic_session = get_active_session()

    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("dashboard")

    invoices = Invoice.objects.filter(
        fee_structure__academic_session=academic_session
    ).select_related(
        "student__user",
        "student__class_arm",
        "fee_structure",
        "fee_structure__academic_term",
        "fee_structure__academic_class",
    )

    # If logged in as student, filter to only their own invoices
    if request.user.role == User.Role.STUDENT:
        invoices = invoices.filter(student__user=request.user)

    term_id = request.GET.get("term")
    status = request.GET.get("status")
    search = request.GET.get("q")

    if term_id:
        invoices = invoices.filter(fee_structure__academic_term_id=term_id)

    if status:
        invoices = invoices.filter(status=status)

    if search:
        invoices = invoices.filter(
            Q(invoice_number__icontains=search)
            | Q(student__registration_number__icontains=search)
            | Q(student__user__first_name__icontains=search)
            | Q(student__user__last_name__icontains=search)
        )

    terms = AcademicTerm.objects.filter(academic_session=academic_session).order_by(
        "start_date"
    )
    from_student = request.GET.get("from") == "student"

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "invoices": invoices,
        "selected_term_id": term_id,
        "selected_status": status,
        "search": search or "",
        "from_student": from_student,
    }

    return render(request, "finance/invoices.html", context)


@login_required
def invoice_detail(request, invoice_id):
    invoice = get_object_or_404(
        Invoice.objects.select_related(
            "student__user",
            "student__class_arm",
            "fee_structure__academic_session",
            "fee_structure__academic_term",
            "fee_structure__academic_class",
        ),
        pk=invoice_id,
    )

    # Student security verification
    if request.user.role == User.Role.STUDENT:
        if invoice.student.user != request.user:
            raise PermissionDenied
        from_student = True
    else:
        from_student = False

    payments = invoice.payments.all().order_by("-payment_date", "-id")

    context = {
        "invoice": invoice,
        "payments": payments,
        "from_student": from_student,
    }

    return render(request, "finance/invoice_detail.html", context)


@role_required([User.Role.ADMIN, User.Role.SUPER_ADMIN, User.Role.ACCOUNTANT])
def record_payment(request, invoice_id):
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    balance = invoice.balance

    if request.method == "POST":
        amount_raw = request.POST.get("amount")
        method = request.POST.get("method")
        reference = request.POST.get("reference", "").strip()

        try:
            amount = Decimal(amount_raw)
        except (TypeError, ValueError, ArithmeticError):
            messages.error(request, "Enter a valid payment amount.")
            return redirect("finance:record_payment", invoice_id=invoice.id)

        if amount <= 0:
            messages.error(request