from django.contrib import admin, messages

from .models import (
    FeeStructure,
    FeeItem,
    Invoice,
    InvoiceItem,
    Payment,
    Receipt,
)
from .services import generate_invoices_for_fee_structure


class FeeItemInline(admin.TabularInline):
    model = FeeItem
    extra = 1


@admin.action(description="Generate invoices for selected fee structures")
def generate_invoices(modeladmin, request, queryset):
    total_created = 0

    for fee_structure in queryset:
        invoices = generate_invoices_for_fee_structure(fee_structure)
        total_created += len(invoices)

    messages.success(
        request,
        f"{total_created} invoice(s) generated successfully."
    )


@admin.register(FeeStructure)
class FeeStructureAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "academic_session",
        "academic_term",
        "academic_class",
        "active",
    )

    list_filter = (
        "academic_session",
        "academic_term",
        "academic_class",
        "active",
    )

    search_fields = ("name",)

    inlines = [FeeItemInline]

    actions = [generate_invoices]


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "invoice_number",
        "student",
        "fee_structure",
        "issue_date",
        "status",
        "total_display",
        "paid_display",
        "balance_display",
    )

    list_filter = (
        "status",
        "fee_structure__academic_session",
        "fee_structure__academic_term",
    )

    search_fields = (
        "invoice_number",
        "student__registration_number",
        "student__user__first_name",
        "student__user__last_name",
    )

    inlines = [InvoiceItemInline]

    @admin.display(description="Total")
    def total_display(self, obj):
        return obj.total_amount

    @admin.display(description="Paid")
    def paid_display(self, obj):
        return obj.amount_paid

    @admin.display(description="Balance")
    def balance_display(self, obj):
        return obj.balance


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "invoice",
        "amount",
        "payment_date",
        "method",
        "reference",
    )

    list_filter = (
        "method",
        "payment_date",
    )

    search_fields = (
        "invoice__invoice_number",
        "reference",
    )


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "receipt_number",
        "payment",
        "issued_at",
    )

    search_fields = (
        "receipt_number",
        "payment__invoice__invoice_number",
    )