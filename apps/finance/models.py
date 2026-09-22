from django.db import models
from decimal import Decimal
from django.conf import settings
from apps.students.models import Student
from apps.academics.models import AcademicSession, AcademicTerm, AcademicClass
from django.conf import settings



class FeeStructure(models.Model):
    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.CASCADE,
        related_name="fee_structures",
    )
    academic_term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.CASCADE,
        related_name="fee_structures",
    )
    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        related_name="fee_structures",
    )
    name = models.CharField(max_length=150)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - {self.academic_class}"


class FeeItem(models.Model):
    fee_structure = models.ForeignKey(
        FeeStructure,
        on_delete=models.CASCADE,
        related_name="items",
    )
    name = models.CharField(max_length=150)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    def __str__(self):
        return f"{self.name} - {self.amount}"


class Invoice(models.Model):
    STATUS_CHOICES = [
        ("unpaid", "Unpaid"),
        ("partial", "Partially Paid"),
        ("paid", "Paid"),
    ]

    
    student = models.ForeignKey( Student, on_delete=models.PROTECT, related_name="invoices",)
    
    fee_structure = models.ForeignKey(
        FeeStructure,
        on_delete=models.PROTECT,
        related_name="invoices",
    )

    invoice_number = models.CharField(
        max_length=30,
        unique=True,
    )

    issue_date = models.DateField(
        auto_now_add=True,
    )

    due_date = models.DateField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="unpaid",
    )

    notes = models.TextField(
        blank=True,
    )

    def __str__(self):
        return self.invoice_number

    @property
    def total_amount(self):
        return sum(
            item.amount
            for item in self.items.all()
        )

    @property
    def amount_paid(self):
        return sum(
            payment.amount
            for payment in self.payments.all()
        )

    @property
    def balance(self):
        return self.total_amount - self.amount_paid




class InvoiceItem(models.Model):

    CATEGORY_CHOICES = [
        ("fee", "School Fee"),
        ("additional", "Additional Charge"),
    ]

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items",
    )

    name = models.CharField(max_length=150)

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default="fee",
    )

    def __str__(self):
        return f"{self.name} - {self.amount}"








class Payment(models.Model):
    METHOD_CHOICES = [
        ("cash", "Cash"),
        ("bank", "Bank Transfer"),
        ("pos", "POS"),
        ("online", "Online"),
    ]

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    payment_date = models.DateField(
        auto_now_add=True,
    )

    method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
    )

    reference = models.CharField(
        max_length=100,
        blank=True,
    )

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.amount}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)

    
        invoice = self.invoice

        paid = invoice.amount_paid
        total = invoice.total_amount

        if paid <= 0:
            invoice.status = "unpaid"
        elif paid >= total:
            invoice.status = "paid"
        else:
            invoice.status = "partial"

        invoice.save(update_fields=["status"])

        if is_new:
            Receipt.objects.create(
                payment=self,
                receipt_number=f"RCT-{self.pk:05d}",
            )
   


class Receipt(models.Model):
    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name="receipt",
    )
    receipt_number = models.CharField(
        max_length=30,
        unique=True,
    )
    issued_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return self.receipt_number


class ResultAccessControl(models.Model):

    student = models.OneToOneField(
        Student,
        on_delete=models.CASCADE,
        related_name="result_access_control",
    )

    blocked = models.BooleanField(
        default=False,
    )

    reason = models.CharField(
        max_length=255,
        blank=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    def __str__(self):
        status = "Blocked" if self.blocked else "Allowed"

        return (
            f"{self.student} - {status}"
        )

