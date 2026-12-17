from django.conf import settings
from django.core.mail import send_mail


def send_payment_receipt_email(receipt):
    invoice = receipt.payment.invoice
    student = invoice.student
    user = student.user

    guardian_email = (getattr(student, "guardian_email", "") or "").strip()
    student_email = (getattr(user, "email", "") or "").strip()
    recipient_email = (getattr(student, "guardian_email", "") or "").strip()
    if not recipient_email:
        return False, "No guardian email is on file for this student."


    if not recipient_email:
        return False, "No parent/guardian or student email address is set for this record."

    recipient_label = "parent/guardian" if guardian_email else "student"
    greeting_name = (
        (getattr(student, "guardian_name", "") or "").strip()
        or user.get_full_name()
        or user.username
    )
    student_name = user.get_full_name() or user.username

    session_name = invoice.fee_structure.academic_session
    term_name = invoice.fee_structure.academic_term.name
    method_display = (
        receipt.payment.get_method_display()
        if hasattr(receipt.payment, "get_method_display")
        else getattr(receipt.payment, "method", "N/A")
    )
    issued_str = (
        receipt.issued_at.strftime("%d %b %Y, %I:%M %p")
        if getattr(receipt, "issued_at", None)
        else ""
    )

    subject = f"Payment Receipt - {receipt.receipt_number} ({student_name})"
    lines = [
        f"Dear {greeting_name},",
        "",
        f"Thank you for your payment for {student_name}. Here are the official receipt details:",
        f"Student Name: {student_name}",
        f"Admission No.: {student.registration_number}",
        f"Receipt No.: {receipt.receipt_number}",
        f"Invoice No.: {invoice.invoice_number}",
        f"Session: {session_name}",
        f"Term: {term_name}",
        f"Amount Paid: NGN {receipt.payment.amount:,.2f}",
        f"Payment Method: {method_display}",
        f"Reference: {receipt.payment.reference or '—'}",
    ]
    if issued_str:
        lines.append(f"Date Issued: {issued_str}")
    lines.extend(["", "Best regards,", "Finance / Bursary Office"])

    try:
        send_mail(
            subject=subject,
            message="\n".join(lines),
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None) or settings.EMAIL_HOST_USER,
            recipient_list=[recipient_email],
            fail_silently=False,
        )
        return True, f"Receipt emailed to {recipient_label} ({recipient_email})."
    except Exception as exc:
        return False, f"Could not send email: {exc}"