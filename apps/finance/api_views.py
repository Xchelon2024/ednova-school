import json
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View

from apps.accounts.models import User
from apps.academics.models import AcademicClass, AcademicSession, AcademicTerm, ClassArm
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
from .emails import send_payment_receipt_email
from .services import generate_invoices_for_fee_structure


def _parse_json(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse({"error": "Invalid JSON payload."}, status=400)


def _is_finance_staff(user):
    return user.is_superuser or user.role in (
        User.Role.SUPER_ADMIN,
        User.Role.ADMIN,
        User.Role.ACCOUNTANT,
    )


def _get_active_session():
    if hasattr(AcademicSession, "is_active"):
        return AcademicSession.objects.filter(is_active=True).first()
    return AcademicSession.objects.filter(is_current=True).first()


def _student_name(student):
    if hasattr(student, "full_name") and student.full_name:
        return student.full_name
    user = getattr(student, "user", None)
    if user:
        full = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
        return full or getattr(user, "username", str(student))
    return str(student)


def _serialize_fee_structure(fs):
    items = list(fs.items.all())
    total = sum((i.amount for i in items), Decimal("0.00"))
    student_count = Student.objects.filter(
        class_arm__academic_class=fs.academic_class
    ).count()

    invoice_count = fs.invoices.count()
    return {
        "id": fs.id,
        "name": fs.name,
        "active": fs.active,
        "academic_session_id": fs.academic_session_id,
        "session_name": str(fs.academic_session),
        "academic_term_id": fs.academic_term_id,
        "term_name": str(fs.academic_term),
        "academic_class_id": fs.academic_class_id,
        "class_name": str(fs.academic_class),
        "student_count": student_count,
        "invoice_count": invoice_count,
        "total_amount": f"{total:.2f}",
        "items": [
            {"id": i.id, "name": i.name, "amount": f"{i.amount:.2f}"} for i in items
        ],
    }


def _serialize_invoice(inv, include_details=False):
    total = inv.total_amount
    paid = inv.amount_paid
    bal = inv.balance
    arm = getattr(inv.student, "class_arm", None)
    payload = {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "student_id": inv.student_id,
        "student_name": _student_name(inv.student),
        "registration_number": getattr(inv.student, "registration_number", ""),
        "class_arm_name": str(arm) if arm else "",
        "class_arm_id": inv.student.class_arm_id,
        "class_arm_name": str(arm) if arm else str(inv.fee_structure.academic_class),
        "fee_structure_id": inv.fee_structure_id,
        "fee_structure_name": inv.fee_structure.name,
        "term_name": str(inv.fee_structure.academic_term),
        "class_name": str(inv.fee_structure.academic_class),
        "issue_date": inv.issue_date.isoformat() if inv.issue_date else "",
        "due_date": inv.due_date.isoformat() if inv.due_date else "",
        "status": inv.status,
        "status_display": inv.get_status_display(),
        "total_amount": f"{total:.2f}",
        "amount_paid": f"{paid:.2f}",
        "balance": f"{bal:.2f}",
        "notes": inv.notes,
    }
    if include_details:
        payload["items"] = [
            {
                "id": it.id,
                "name": it.name,
                "amount": f"{it.amount:.2f}",
                "category": it.category,
                "category_display": it.get_category_display(),
            }
            for it in inv.items.all()
        ]
        payload["payments"] = [
            {
                "id": p.id,
                "amount": f"{p.amount:.2f}",
                "payment_date": p.payment_date.isoformat() if p.payment_date else "",
                "method": p.method,
                "method_display": p.get_method_display(),
                "reference": p.reference,
                "receipt_id": p.receipt.id if hasattr(p, "receipt") else None,
                "receipt_number": p.receipt.receipt_number if hasattr(p, "receipt") else "",
            }
            for p in inv.payments.select_related("receipt").order_by("-payment_date", "-id")
        ]
    return payload


@method_decorator(login_required, name="dispatch")
class FinanceOverviewAPIView(View):
    def get(self, request):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        session = _get_active_session()
        if not session:
            return JsonResponse(
                {"error": "No active academic session has been set."}, status=400
            )

        terms = list(
            AcademicTerm.objects.filter(academic_session=session).order_by("start_date")
        )
        classes = list(AcademicClass.objects.order_by("name"))
        arms = list(ClassArm.objects.select_related("academic_class").order_by("academic_class__name", "name"))

        term_param = (request.GET.get("term") or "").strip()
        if term_param:
            selected_term = get_object_or_404(
                AcademicTerm, pk=term_param, academic_session=session
            )
        else:
            selected_term = (
                AcademicTerm.objects.filter(academic_session=session, is_current=True).first()
                or (terms[0] if terms else None)
            )

        invoices_qs = Invoice.objects.filter(
            fee_structure__academic_session=session
        ).select_related(
            "student__user",
            "student__class_arm",
            "fee_structure__academic_term",
            "fee_structure__academic_class",
        ).prefetch_related("items", "payments")

        if selected_term:
            invoices_qs = invoices_qs.filter(fee_structure__academic_term=selected_term)

        invoices_list = list(invoices_qs)

        total_billed = Decimal("0.00")
        total_collected = Decimal("0.00")
        additional_charges = Decimal("0.00")

        for inv in invoices_list:
            total_billed += inv.total_amount
            total_collected += inv.amount_paid
            additional_charges += sum(
                (it.amount for it in inv.items.all() if it.category == "additional"),
                Decimal("0.00"),
            )

        outstanding = total_billed - total_collected
        collection_rate = (
            round((total_collected / total_billed) * Decimal("100"), 2)
            if total_billed > 0
            else Decimal("0.00")
        )

        student_ids = {inv.student_id for inv in invoices_list}
        students_owing = {inv.student_id for inv in invoices_list if inv.balance > 0}
        students_paid = {inv.student_id for inv in invoices_list if inv.status == "paid"}

        fee_structures = list(
            FeeStructure.objects.filter(academic_session=session)
            .select_related("academic_session", "academic_term", "academic_class")
            .prefetch_related("items", "invoices")
            .order_by("academic_term__start_date", "academic_class__name")
        )

        students = list(
            Student.objects.select_related("user", "class_arm", "class_arm__academic_class")
            .prefetch_related("result_access_control")
            .order_by("registration_number")
        )

        return JsonResponse({
            "can_manage_finance": _is_finance_staff(request.user),
            "academic_session": {"id": session.id, "name": str(session)},
            "selected_term_id": selected_term.id if selected_term else None,
            "terms": [{"id": t.id, "name": str(t), "is_current": t.is_current} for t in terms],
            "classes": [{"id": c.id, "name": c.name} for c in classes],
            "payment_methods": [{"value": v, "label": l} for v, l in Payment.METHOD_CHOICES],
            "summary": {
                "total_billed": f"{total_billed:.2f}",
                "total_collected": f"{total_collected:.2f}",
                "outstanding": f"{outstanding:.2f}",
                "additional_charges": f"{additional_charges:.2f}",
                "collection_rate": f"{collection_rate:.2f}",
                "invoice_count": len(invoices_list),
                "paid_count": sum(1 for i in invoices_list if i.status == "paid"),
                "partial_count": sum(1 for i in invoices_list if i.status == "partial"),
                "unpaid_count": sum(1 for i in invoices_list if i.status == "unpaid"),
                "students_billed": len(student_ids),
                "students_owing": len(students_owing),
                "students_paid": len(students_paid),
            },
            "fee_structures": [_serialize_fee_structure(fs) for fs in fee_structures],
            "invoices": [_serialize_invoice(inv) for inv in invoices_list],
            "students": [
                {
                    "id": st.id,
                    "name": _student_name(st),
                    "registration_number": getattr(st, "registration_number", ""),
                    "class_label": str(st.class_arm) if st.class_arm else "",
                    "blocked": bool(
                        getattr(st, "result_access_control", None)
                        and st.result_access_control.blocked
                    ),
                    "reason": (
                        st.result_access_control.reason
                        if getattr(st, "result_access_control", None)
                        else ""
                    ),
                }
                for st in students
            ],
        })


@method_decorator(login_required, name="dispatch")
class FeeStructureListCreateAPIView(View):
    def post(self, request):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        session = _get_active_session()
        if not session:
            return JsonResponse(
                {"error": "No active academic session has been set."}, status=400
            )
        data, err = _parse_json(request)
        if err:
            return err

        term_id = data.get("academic_term_id")
        class_id = data.get("academic_class_id")
        name = (data.get("name") or "").strip()
        raw_items = data.get("items") or []

        if not term_id or not class_id or not name:
            return JsonResponse(
                {"error": "Term, class, and fee structure name are required."}, status=400
            )

        term = get_object_or_404(AcademicTerm, pk=term_id, academic_session=session)
        academic_class = get_object_or_404(AcademicClass, pk=class_id)

        with transaction.atomic():
            fs = FeeStructure.objects.create(
                academic_session=session,
                academic_term=term,
                academic_class=academic_class,
                name=name,
            )
            for item in raw_items:
                item_name = (item.get("name") or "").strip()
                raw_amt = item.get("amount")
                if not item_name or raw_amt is None or str(raw_amt).strip() == "":
                    continue
                try:
                    amt = Decimal(str(raw_amt))
                except (InvalidOperation, ValueError):
                    continue
                if amt > 0:
                    FeeItem.objects.create(fee_structure=fs, name=item_name, amount=amt)

        return JsonResponse(
            {
                "message": "Fee structure created successfully.",
                "fee_structure": _serialize_fee_structure(fs),
            },
            status=201,
        )


@method_decorator(login_required, name="dispatch")
class GenerateInvoicesAPIView(View):
    def post(self, request, fee_structure_id):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        fs = get_object_or_404(FeeStructure.objects.prefetch_related("items"), pk=fee_structure_id)
        created = generate_invoices_for_fee_structure(fs)
        return JsonResponse({
            "message": f"{len(created)} invoice(s) generated successfully.",
            "created_count": len(created),
        })


@method_decorator(login_required, name="dispatch")
class InvoiceListAPIView(View):
    def get(self, request):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        session = _get_active_session()
        if not session:
            return JsonResponse(
                {"error": "No active academic session has been set."}, status=400
            )

        qs = Invoice.objects.filter(
            fee_structure__academic_session=session
        ).select_related(
            "student__user",
            "student__class_arm",
            "fee_structure__academic_term",
            "fee_structure__academic_class",
        ).prefetch_related("items", "payments")

        term_id = (request.GET.get("term") or "").strip()
        status = (request.GET.get("status") or "").strip()
        search = (request.GET.get("q") or "").strip()

        if term_id:
            qs = qs.filter(fee_structure__academic_term_id=term_id)
        if status:
            qs = qs.filter(status=status)
        if search:
            qs = qs.filter(
                Q(invoice_number__icontains=search)
                | Q(student__registration_number__icontains=search)
                | Q(student__user__first_name__icontains=search)
                | Q(student__user__last_name__icontains=search)
            )

        return JsonResponse({
            "invoices": [_serialize_invoice(inv) for inv in qs],
        })


@method_decorator(login_required, name="dispatch")
class InvoiceDetailAPIView(View):
    def get(self, request, invoice_id):
        inv = get_object_or_404(
            Invoice.objects.select_related(
                "student__user",
                "student__class_arm",
                "fee_structure__academic_session",
                "fee_structure__academic_term",
                "fee_structure__academic_class",
            ).prefetch_related("items", "payments__receipt"),
            pk=invoice_id,
        )
        if not _is_finance_staff(request.user) and inv.student.user != request.user:
            return JsonResponse({"error": "Permission denied."}, status=403)
        return JsonResponse({"invoice": _serialize_invoice(inv, include_details=True)})


@method_decorator(login_required, name="dispatch")
class RecordPaymentAPIView(View):
    def post(self, request, invoice_id):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        inv = get_object_or_404(
            Invoice.objects.prefetch_related("items", "payments"), pk=invoice_id
        )
        data, err = _parse_json(request)
        if err:
            return err

        raw_amount = data.get("amount")
        method = (data.get("method") or "").strip()
        reference = (data.get("reference") or "").strip()

        try:
            amount = Decimal(str(raw_amount))
        except (InvalidOperation, TypeError, ValueError):
            return JsonResponse({"error": "Enter a valid payment amount."}, status=400)

        if amount <= 0:
            return JsonResponse(
                {"error": "Payment amount must be greater than zero."}, status=400
            )

        balance = inv.balance
        if amount > balance:
            return JsonResponse(
                {"error": f"Payment cannot exceed the outstanding balance of {balance}."},
                status=400,
            )

        if method not in dict(Payment.METHOD_CHOICES):
            return JsonResponse({"error": "Select a valid payment method."}, status=400)

        payment = Payment.objects.create(
            invoice=inv,
            amount=amount,
            method=method,
            reference=reference,
        )
        receipt = getattr(payment, "receipt", None)
        return JsonResponse(
            {
                "message": "Payment recorded successfully.",
                "receipt_id": receipt.id if receipt else None,
                "receipt_number": receipt.receipt_number if receipt else "",
                "invoice": _serialize_invoice(inv, include_details=True),
            },
            status=201,
        )


@method_decorator(login_required, name="dispatch")
class AddInvoiceChargeAPIView(View):
    def post(self, request, invoice_id):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        inv = get_object_or_404(
            Invoice.objects.prefetch_related("items", "payments"), pk=invoice_id
        )
        data, err = _parse_json(request)
        if err:
            return err

        name = (data.get("name") or "").strip()
        raw_amount = data.get("amount")
        if not name or raw_amount is None or str(raw_amount).strip() == "":
            return JsonResponse(
                {"error": "Please enter the charge description and amount."}, status=400
            )
        try:
            amount = Decimal(str(raw_amount))
        except (InvalidOperation, ValueError):
            return JsonResponse({"error": "Enter a valid charge amount."}, status=400)
        if amount <= 0:
            return JsonResponse({"error": "Charge amount must be greater than zero."}, status=400)

        InvoiceItem.objects.create(
            invoice=inv,
            name=name,
            amount=amount,
            category="additional",
        )
        # Recalculate invoice status if balance increased
        paid = inv.amount_paid
        total = inv.total_amount
        if paid <= 0:
            inv.status = "unpaid"
        elif paid >= total:
            inv.status = "paid"
        else:
            inv.status = "partial"
        inv.save(update_fields=["status"])

        return JsonResponse(
            {
                "message": "Additional charge added to invoice.",
                "invoice": _serialize_invoice(inv, include_details=True),
            },
            status=201,
        )


@method_decorator(login_required, name="dispatch")
class ResultAccessControlAPIView(View):
    def post(self, request, student_id):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)
        student = get_object_or_404(Student, pk=student_id)
        data, err = _parse_json(request)
        if err:
            return err

        action = (data.get("action") or "").strip()
        reason = (data.get("reason") or "").strip()
        control, _ = ResultAccessControl.objects.get_or_create(student=student)

        if action == "block":
            control.blocked = True
            control.reason = reason or "Outstanding school fees."
            control.save()
            msg = "Result access blocked successfully."
        elif action == "allow":
            control.blocked = False
            control.reason = ""
            control.save()
            msg = "Result access restored successfully."
        else:
            return JsonResponse({"error": "Action must be 'block' or 'allow'."}, status=400)

        return JsonResponse({
            "message": msg,
            "blocked": control.blocked,
            "reason": control.reason,
        })




def _serialize_receipt(receipt):
    payment = receipt.payment
    invoice = payment.invoice
    student = invoice.student
    arm = getattr(student, "class_arm", None)
    user = getattr(student, "user", None)
    guardian_email = (getattr(student, "guardian_email", "") or "").strip()
    student_email = (getattr(user, "email", "") or "").strip()

    return {
        "id": receipt.id,
        "receipt_number": receipt.receipt_number,
        "issued_at": receipt.issued_at.strftime("%d %b %Y, %I:%M %p") if receipt.issued_at else "",
        "payment_id": payment.id,
        "amount": f"{payment.amount:.2f}",
        "method": payment.method,
        "method_display": payment.get_method_display(),
        "reference": payment.reference or "",
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "invoice_status": invoice.status,
        "invoice_total": f"{invoice.total_amount:.2f}",
        "invoice_paid": f"{invoice.amount_paid:.2f}",
        "invoice_balance": f"{invoice.balance:.2f}",
        "term_name": str(invoice.fee_structure.academic_term),
        "session_name": str(invoice.fee_structure.academic_session),
        "class_name": str(invoice.fee_structure.academic_class),
        "class_arm_name": str(arm) if arm else str(invoice.fee_structure.academic_class),
        "student_id": student.id,
        "student_name": _student_name(student),
        "registration_number": getattr(student, "registration_number", "") or "",
        "guardian_name": (getattr(student, "guardian_name", "") or "").strip(),
        "guardian_email": guardian_email,
        "student_email": student_email,
        "recipient_email": guardian_email or student_email,
    }


@method_decorator(login_required, name="dispatch")
class ReceiptListAPIView(View):
    def get(self, request):
        session = _get_active_session()
        if not session:
            return JsonResponse(
                {"error": "No active academic session has been set."}, status=400
            )

        qs = Receipt.objects.filter(
            payment__invoice__fee_structure__academic_session=session,
        ).select_related(
            "payment",
            "payment__invoice",
            "payment__invoice__student__user",
            "payment__invoice__student__class_arm",
            "payment__invoice__student__class_arm__academic_class",
            "payment__invoice__fee_structure__academic_session",
            "payment__invoice__fee_structure__academic_term",
            "payment__invoice__fee_structure__academic_class",
        ).prefetch_related(
            "payment__invoice__items",
            "payment__invoice__payments",
        )

        if not _is_finance_staff(request.user):
            qs = qs.filter(payment__invoice__student__user=request.user)

        term_id = (request.GET.get("term") or "").strip()
        method = (request.GET.get("method") or "").strip()
        search = (request.GET.get("q") or "").strip()

        if term_id:
            qs = qs.filter(payment__invoice__fee_structure__academic_term_id=term_id)
        if method:
            qs = qs.filter(payment__method=method)
        if search:
            qs = qs.filter(
                Q(receipt_number__icontains=search)
                | Q(payment__invoice__invoice_number__icontains=search)
                | Q(payment__reference__icontains=search)
                | Q(payment__invoice__student__registration_number__icontains=search)
                | Q(payment__invoice__student__user__first_name__icontains=search)
                | Q(payment__invoice__student__user__last_name__icontains=search)
            )

        receipts = list(qs.order_by("-issued_at", "-id"))
        total_amount = sum(
            (r.payment.amount for r in receipts), Decimal("0.00")
        )

        return JsonResponse({
            "total_amount": f"{total_amount:.2f}",
            "receipts": [_serialize_receipt(r) for r in receipts],
        })


@method_decorator(login_required, name="dispatch")
class ReceiptSendEmailAPIView(View):
    def post(self, request, receipt_id):
        if not _is_finance_staff(request.user):
            return JsonResponse({"error": "Permission denied."}, status=403)

        receipt = get_object_or_404(
            Receipt.objects.select_related(
                "payment__invoice__student__user",
                "payment__invoice__fee_structure__academic_session",
                "payment__invoice__fee_structure__academic_term",
            ),
            pk=receipt_id,
        )

        ok, message = send_payment_receipt_email(receipt)
        return JsonResponse(
            {"ok": ok, "message": message, "error": "" if ok else message},
            status=200 if ok else 400,
        )
