from functools import wraps
from django.core.exceptions import PermissionDenied
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.academics.models import AcademicSession, AcademicTerm, AcademicClass
from apps.students.models import Student
from .services import generate_invoices_for_fee_structure
from .models import ResultAccessControl

from .models import (
    FeeStructure,
    FeeItem,
    Invoice,
    InvoiceItem,
    Payment,
    Receipt,
)
from django.core.exceptions import PermissionDenied

from django.views.decorators.http import require_POST





def _handles_money(user):
    return user.is_superuser or user.role in ("SUPER_ADMIN", "ADMIN", "ACCOUNTANT")


def finance_only(view):
    """School-wide money pages: admins and accountants only."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not _handles_money(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


def get_active_session():
    """Helper to retrieve the active/current AcademicSession regardless of field name."""
    if hasattr(AcademicSession, 'is_active'):
        return AcademicSession.objects.filter(is_active=True).first()
    return AcademicSession.objects.filter(is_current=True).first()


def get_active_term(academic_session):
    """Helper to retrieve the active/current AcademicTerm for a session."""
    if hasattr(AcademicTerm, 'is_active'):
        term = AcademicTerm.objects.filter(academic_session=academic_session, is_active=True).first()
    else:
        term = AcademicTerm.objects.filter(academic_session=academic_session, is_current=True).first()
    return term or AcademicTerm.objects.filter(academic_session=academic_session).order_by("start_date").first()

@login_required
@finance_only
def finance_dashboard(request):

    
   

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")


    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")

    selected_term_id = request.GET.get("term")

    if selected_term_id:
        selected_term = get_object_or_404(
            AcademicTerm,
            pk=selected_term_id,
            academic_session=academic_session,
        )
    else:
        selected_term = AcademicTerm.objects.filter(
            academic_session=academic_session,
            is_current=True,
        ).first() or terms.first()

    invoices = Invoice.objects.filter(
        fee_structure__academic_session=academic_session,
    ).prefetch_related(
        "items",
        "payments",
    )

    if selected_term:
        invoices = invoices.filter(
            fee_structure__academic_term=selected_term
        )

    # -------------------------------------------------
    # FINANCIAL TOTALS
    # -------------------------------------------------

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

    outstanding = (
        total_billed - total_collected
    )

    # -------------------------------------------------
    # INVOICE COUNTS
    # -------------------------------------------------

    invoice_count = invoices.count()

    paid_count = invoices.filter(
        status="paid"
    ).count()

    partial_count = invoices.filter(
        status="partial"
    ).count()

    unpaid_count = invoices.filter(
        status="unpaid"
    ).count()

    # -------------------------------------------------
    # STUDENT COUNTS
    # -------------------------------------------------

    student_ids = set(
        invoices.values_list(
            "student_id",
            flat=True,
        )
    )

    students_billed = len(student_ids)

    students_owing = len({
        invoice.student_id
        for invoice in invoices
        if invoice.balance > 0
    })

    students_paid = len({
        invoice.student_id
        for invoice in invoices
        if invoice.status == "paid"
    })

    # -------------------------------------------------
    # COLLECTION RATE
    # -------------------------------------------------

    collection_rate = (
        (total_collected / total_billed) * 100
        if total_billed > 0
        else Decimal("0")
    )

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "selected_term": selected_term,

        # Financial
        "total_billed": total_billed,
        "total_collected": total_collected,
        "outstanding": outstanding,
        "additional_charges": additional_charges,
        "collection_rate": round(
            collection_rate,
            2,
        ),

        # Invoices
        "invoice_count": invoice_count,
        "paid_count": paid_count,
        "partial_count": partial_count,
        "unpaid_count": unpaid_count,

        # Students
        "students_billed": students_billed,
        "students_owing": students_owing,
        "students_paid": students_paid,
    }

    return render(
        request,
        "finance/dashboard.html",
        context,
    )





    
@login_required
@finance_only
def fee_structure_list(request):
    from_student = request.GET.get("from") == "student"

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    fee_structures = FeeStructure.objects.filter(
        academic_session=academic_session,
    ).select_related(
        "academic_term",
        "academic_class",
    ).prefetch_related(
        "items",
    ).order_by(
        "academic_term__start_date",
        "academic_class__name",
    )

    context = {
        "academic_session": academic_session,
        "fee_structures": fee_structures,
        "from_student": from_student
    }

    return render(
        request,
        "finance/fee_structures.html",
        context,
    )


@login_required
@finance_only
def create_fee_structure(request):

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")


    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")

    classes = AcademicClass.objects.all().order_by(
        "name"
    )

    if request.method == "POST":

        term_id = request.POST.get("academic_term")
        class_id = request.POST.get("academic_class")
        name = request.POST.get("name", "").strip()

        if not term_id or not class_id or not name:
            messages.error(
                request,
                "Please complete all required fields.",
            )

            return redirect(
                "finance:create_fee_structure"
            )

        academic_term = get_object_or_404(
            AcademicTerm,
            pk=term_id,
            academic_session=academic_session,
        )

        academic_class = get_object_or_404(
            AcademicClass,
            pk=class_id,
        )

        fee_structure = FeeStructure.objects.create(
            academic_session=academic_session,
            academic_term=academic_term,
            academic_class=academic_class,
            name=name,
        )

        # Add fee items
        item_names = request.POST.getlist("item_name")
        item_amounts = request.POST.getlist("item_amount")

        for item_name, item_amount in zip(
            item_names,
            item_amounts,
        ):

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

        messages.success(
            request,
            "Fee structure created successfully.",
        )

        return redirect(
            "finance:fee_structure_detail",
            fee_structure_id=fee_structure.id,
        )

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "classes": classes,
        
    }

    return render(
        request,
        "finance/create_fee_structure.html",
        context,
    )


@login_required
@finance_only
def fee_structure_detail(request, fee_structure_id):

    fee_structure = get_object_or_404(
        FeeStructure.objects.select_related(
            "academic_session",
            "academic_term",
            "academic_class",
        ).prefetch_related(
            "items",
            "invoices",
        ),
        pk=fee_structure_id,
    )

    items = fee_structure.items.all()

    total = sum(
        item.amount
        for item in items
    )

    student_count = Student.objects.filter(
        class_arm__academic_class=fee_structure.academic_class,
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

    return render(
        request,
        "finance/fee_structure_detail.html",
        context,
    )

@login_required
@finance_only
def invoice_list(request):

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    

  

    academic_session = get_object_or_404(
        AcademicSession,
        pk=academic_session.id,
    )

    invoices = Invoice.objects.filter(
        fee_structure__academic_session=academic_session
    ).select_related(
        "student__user",
        "student__class_arm",
        "fee_structure",
        "fee_structure__academic_term",
        "fee_structure__academic_class",
    )

    term_id = request.GET.get("term")
    status = request.GET.get("status")
    search = request.GET.get("q")

    if term_id:
        invoices = invoices.filter(
            fee_structure__academic_term_id=term_id
        )

    if status:
        invoices = invoices.filter(
            status=status
        )

    if search:
        invoices = invoices.filter(
            Q(invoice_number__icontains=search)
            |
            Q(
                student__registration_number__icontains=search
            )
            |
            Q(
                student__user__first_name__icontains=search
            )
            |
            Q(
                student__user__last_name__icontains=search
            )
        )

    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")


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

    return render(
        request,
        "finance/invoices.html",
        context,
    )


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

    # =====================================================
    # STUDENT ACCESS CONTROL
    # =====================================================

    if request.user.role == request.user.Role.STUDENT:

        # Student must own this invoice
        if invoice.student.user != request.user:
            return redirect("students:dashboard")

        from_student = True

    else:

        # Only admins and accountants may open other people's invoices
        if not _handles_money(request.user):
            raise PermissionDenied

        from_student = False

    payments = invoice.payments.all().order_by(
        "-payment_date",
        "-id",
    )

    context = {
        "invoice": invoice,
        "payments": payments,
        "from_student": from_student,
    }

    return render(
        request,
        "finance/invoice_detail.html",
        context,
    )
@login_required
@finance_only
def record_payment(request, invoice_id):

    # Finance actions are restricted to authorized staff
    if request.user.role not in [
        request.user.Role.SUPER_ADMIN,
        request.user.Role.ADMIN,
        request.user.Role.ACCOUNTANT,
    ]:
        raise PermissionDenied

    invoice = get_object_or_404(
        Invoice,
        pk=invoice_id,
    )

    balance = invoice.balance

    if request.method == "POST":

        amount_raw = request.POST.get("amount")
        method = request.POST.get("method")
        reference = request.POST.get("reference", "").strip()

        try:
            amount = Decimal(amount_raw)

        except (TypeError, ValueError, ArithmeticError):

            messages.error(
                request,
                "Enter a valid payment amount.",
            )

            return redirect(
                "finance:record_payment",
                invoice_id=invoice.id,
            )

        if amount <= 0:

            messages.error(
                request,
                "Payment amount must be greater than zero.",
            )

            return redirect(
                "finance:record_payment",
                invoice_id=invoice.id,
            )

        if amount > balance:

            messages.error(
                request,
                f"Payment cannot exceed the outstanding balance of {balance}.",
            )

            return redirect(
                "finance:record_payment",
                invoice_id=invoice.id,
            )

        payment = Payment.objects.create(
            invoice=invoice,
            amount=amount,
            method=method,
            reference=reference,
        )

        return redirect(
            "finance:receipt_detail",
            receipt_id=payment.receipt.id,
        )

    context = {
        "invoice": invoice,
        "balance": balance,
    }

    return render(
        request,
        "finance/payment_form.html",
        context,
    )
@login_required
def receipt_detail(request, receipt_id):

    from_student = request.GET.get("from") == "student"

    receipt = get_object_or_404(
        Receipt.objects.select_related(
            "payment__invoice__student__user",
            "payment__invoice__fee_structure__academic_session",
            "payment__invoice__fee_structure__academic_term",
        ),
        pk=receipt_id,
    )

    # A student sees only their own receipt
    if not _handles_money(request.user) and receipt.payment.invoice.student.user != request.user:
        raise PermissionDenied

    return render(
        request,
        "finance/receipt.html",
        {
            "receipt": receipt,
            "from_student": from_student,
        },
    )

@login_required
@finance_only
def generate_invoices(request, fee_structure_id):

    fee_structure = get_object_or_404(
        FeeStructure.objects.select_related(
            "academic_session",
            "academic_term",
            "academic_class",
        ).prefetch_related(
            "items",
        ),
        pk=fee_structure_id,
    )

    students = Student.objects.filter(
        class_arm__academic_class=fee_structure.academic_class,
    )

    existing_count = Invoice.objects.filter(
        fee_structure=fee_structure,
    ).count()

    student_count = students.count()

    new_count = max(
        student_count - existing_count,
        0,
    )

    if request.method == "POST":

        created_invoices = generate_invoices_for_fee_structure(
            fee_structure
        )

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

    return render(
        request,
        "finance/generate_invoices.html",
        context,
    )

@login_required
@finance_only
def student_financial_account(request, student_id):

    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "class_arm",
        ),
        pk=student_id,
    )

    invoices = (
        Invoice.objects.filter(
            student=student,
        )
        .select_related(
            "fee_structure",
            "fee_structure__academic_session",
            "fee_structure__academic_term",
            "fee_structure__academic_class",
        )
        .prefetch_related(
            "payments",
        )
        .order_by(
            "-fee_structure__academic_term__start_date",
            "-id",
        )
    )

    total_billed = sum(
        invoice.total_amount
        for invoice in invoices
    )

    total_paid = sum(
        invoice.amount_paid
        for invoice in invoices
    )

    outstanding = total_billed - total_paid

    context = {
        "student": student,
        "invoices": invoices,
        "total_billed": total_billed,
        "total_paid": total_paid,
        "outstanding": outstanding,
    }

    return render(
        request,
        "finance/student_account.html",
        context,
    )



@login_required
@finance_only
def receipt_list(request):
    academic_session = get_active_session()
    if not academic_session:
        messages.error(request, "No active academic session has been set.")
        return redirect("finance:dashboard")

    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")

    selected_term_id = request.GET.get("term", "").strip()
    selected_method = request.GET.get("method", "").strip()
    search = request.GET.get("q", "").strip()

    receipts = Receipt.objects.filter(
        payment__invoice__fee_structure__academic_session=academic_session,
    ).select_related(
        "payment",
        "payment__invoice",
        "payment__invoice__student__user",
        "payment__invoice__student__class_arm",
        "payment__invoice__fee_structure__academic_term",
    )

    if selected_term_id:
        receipts = receipts.filter(
            payment__invoice__fee_structure__academic_term_id=selected_term_id
        )

    if selected_method:
        receipts = receipts.filter(payment__method=selected_method)

    if search:
        receipts = receipts.filter(
            Q(receipt_number__icontains=search)
            | Q(payment__invoice__invoice_number__icontains=search)
            | Q(payment__reference__icontains=search)
            | Q(payment__invoice__student__registration_number__icontains=search)
            | Q(payment__invoice__student__user__first_name__icontains=search)
            | Q(payment__invoice__student__user__last_name__icontains=search)
        )

    receipts = receipts.order_by("-issued_at", "-id")

    total_amount = sum((r.payment.amount for r in receipts), Decimal("0.00"))
    method_choices = getattr(Payment, "Method", None)
    payment_methods = method_choices.choices if method_choices else []

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "receipts": receipts,
        "total_amount": total_amount,
        "payment_methods": payment_methods,
        "selected_term_id": selected_term_id,
        "selected_method": selected_method,
        "search": search,
    }
    return render(request, "finance/receipt_list.html", context)


@login_required
@finance_only
def outstanding_fees_report(request):

    academic_session = get_active_session()

    if not academic_session:
        messages.error(
            request,
            "No active academic session has been set.",
        )
        return redirect("staff:teacher_dashboard")

    terms = AcademicTerm.objects.filter(
        academic_session=academic_session
    ).order_by("start_date")

    selected_term_id = request.GET.get("term")
    selected_class_id = request.GET.get("class_id")
    search = request.GET.get("q", "").strip()

    invoices = Invoice.objects.filter(
        fee_structure__academic_session=academic_session,
    ).select_related(
        "student__user",
        "student__class_arm",
        "fee_structure",
        "fee_structure__academic_term",
        "fee_structure__academic_class",
    )

    if selected_term_id:
        invoices = invoices.filter(
            fee_structure__academic_term_id=selected_term_id
        )

    if selected_class_id:
        invoices = invoices.filter(
            fee_structure__academic_class_id=selected_class_id
        )

    if search:
        invoices = invoices.filter(
            Q(
                student__registration_number__icontains=search
            )
            |
            Q(
                student__user__first_name__icontains=search
            )
            |
            Q(
                student__user__last_name__icontains=search
            )
            |
            Q(
                invoice_number__icontains=search
            )
        )

    outstanding_invoices = [
        invoice
        for invoice in invoices
        if invoice.balance > 0
    ]

    total_billed = sum(
        invoice.total_amount
        for invoice in outstanding_invoices
    )

    total_paid = sum(
        invoice.amount_paid
        for invoice in outstanding_invoices
    )

    total_outstanding = sum(
        invoice.balance
        for invoice in outstanding_invoices
    )

    classes = AcademicClass.objects.all().order_by(
        "name"
    )

    context = {
        "academic_session": academic_session,
        "terms": terms,
        "classes": classes,
        "invoices": outstanding_invoices,
        "selected_term_id": selected_term_id,
        "selected_class_id": selected_class_id,
        "search": search,
        "total_billed": total_billed,
        "total_paid": total_paid,
        "total_outstanding": total_outstanding,
        "student_count": len(
            {
                invoice.student_id
                for invoice in outstanding_invoices
            }
        ),
    }

    return render(
        request,
        "finance/reports/outstanding_fees.html",
        context,
    )


@login_required
@finance_only
def result_access_control(request, student_id):

    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "class_arm",
            "class_arm__academic_class",
        ),
        pk=student_id,)

    control, created = ResultAccessControl.objects.get_or_create(
        student=student,)

    if request.method == "POST":

        action = request.POST.get("action")
        reason = request.POST.get("reason", "").strip()

        if action == "block":

            control.blocked = True
            control.reason = reason or "Outstanding school fees."
            control.save()

            messages.success(
                request,
                "Result access blocked successfully.",
            )

        elif action == "allow":

            control.blocked = False
            control.reason = ""
            control.save()

            messages.success(
                request,
                "Result access restored successfully.",
            )

        return redirect(
            "finance:result_access_control",
            student_id=student.id,
        )

    context = {
        "student": student,
        "control": control,
    }

    return render(
        request,
        "finance/result_access_control.html",
        context,
    )

@login_required
@finance_only
def add_invoice_charge(request, invoice_id):

    # Finance actions are restricted to authorized staff
    if request.user.role not in [
        request.user.Role.SUPER_ADMIN,
        request.user.Role.ADMIN,
        request.user.Role.ACCOUNTANT,
    ]:
        raise PermissionDenied

    invoice = get_object_or_404(
        Invoice,
        pk=invoice_id,
    )

    if request.method == "POST":

        name = request.POST.get(
            "name",
            ""
        ).strip()

        amount_raw = request.POST.get(
            "amount",
            ""
        ).strip()

        if not name or not amount_raw:
            messages.error(
                request,
                "Please enter the charge description and amount.",
            )

            return redirect(
                "finance:invoice_detail",
                invoice_id=invoice.id,
            )

        try:
            amount = Decimal(amount_raw)

        except (ValueError, TypeError, ArithmeticError):

            messages.error(
                request,
                "Enter a valid amount.",
            )

            return redirect(
                "finance:invoice_detail",
                invoice_id=invoice.id,
            )

        if amount <= 0:

            messages.error(
                request,
                "Charge amount must be greater than zero.",
            )

            return redirect(
                "finance:invoice_detail",
                invoice_id=invoice.id,
            )

        InvoiceItem.objects.create(
            invoice=invoice,
            name=name,
            amount=amount,
            category="additional",
        )

        messages.success(
            request,
            "Additional charge added successfully.",
        )

        return redirect(
            "finance:invoice_detail",
            invoice_id=invoice.id,
        )

    return redirect(
        "finance:invoice_detail",
        invoice_id=invoice.id,
    )


@login_required
def receipt_detail(request, receipt_id):
    from_student = request.GET.get("from") == "student"
    receipt = get_object_or_404(
        Receipt.objects.select_related(
            "payment__invoice__student__user",
            "payment__invoice__fee_structure__academic_session",
            "payment__invoice__fee_structure__academic_term",
        ),
        pk=receipt_id,
    )
    # A student sees only their own receipt
    if not _handles_money(request.user) and receipt.payment.invoice.student.user != request.user:
        raise PermissionDenied

    return render(
        request,
        "finance/receipt.html",
        {
            "receipt": receipt,
            "from_student": from_student,
        },
    )


@login_required
@finance_only
@require_POST
def send_receipt_email_view(request, receipt_id):
    receipt = get_object_or_404(
        Receipt.objects.select_related(
            "payment__invoice__student__user",
            "payment__invoice__fee_structure__academic_session",
            "payment__invoice__fee_structure__academic_term",
        ),
        pk=receipt_id,
    )

    sent, msg = send_payment_receipt_email(receipt)
    if sent:
        messages.success(request, msg)
    else:
        messages.warning(request, msg)

    redirect_url = f"/finance/receipt/{receipt.id}/"
    if request.POST.get("from_student") == "1":
        redirect_url += "?from=student"
    return redirect(redirect_url)