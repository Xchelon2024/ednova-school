from django.urls import path
from . import views

app_name = "finance"

urlpatterns = [

    path(
        "",
        views.finance_dashboard,
        name="dashboard",
    ),

    # =========================
    # FEE STRUCTURES
    # =========================

    path(
        "fees/",
        views.fee_structure_list,
        name="fee_structure_list",
    ),

    path(
        "fees/create/",
        views.create_fee_structure,
        name="create_fee_structure",
    ),

    path(
        "fees/<int:fee_structure_id>/",
        views.fee_structure_detail,
        name="fee_structure_detail",
    ),

    path(
        "fees/<int:fee_structure_id>/generate/",
        views.generate_invoices,
        name="generate_invoices",
    ),

    # =========================
    # INVOICES
    # =========================

    path(
        "invoices/",
        views.invoice_list,
        name="invoice_list",
    ),

    path(
        "invoice/<int:invoice_id>/",
        views.invoice_detail,
        name="invoice_detail",
    ),

    path(
        "invoice/<int:invoice_id>/payment/",
        views.record_payment,
        name="record_payment",
    ),

    # =========================
    # RECEIPTS
    # =========================

    path(
        "receipt/<int:receipt_id>/",
        views.receipt_detail,
        name="receipt_detail",
    ),
    # =========================
    # STUDENT FINANCE
    # =========================

    path(
    "student/<int:student_id>/account/",
    views.student_financial_account,
    name="student_financial_account",),

    # =========================
    #OUTSTANDING FEES
    # =========================

    path(
    "reports/outstanding/",
    views.outstanding_fees_report,
    name="outstanding_fees_report",),


    # =========================
    #RESULT ACCESS CONTROL
    # =========================
    path( "students/<int:student_id>/result-access/",
    views.result_access_control,
    name="result_access_control",),


     # =========================
    # ADDITIONAL INVOICES
    # =========================
    path( "invoice/<int:invoice_id>/add-charge/", views.add_invoice_charge, name="add_invoice_charge",),
    path(
    "receipt/<int:receipt_id>/send-email/",
    views.send_receipt_email_view,
    name="send_receipt_email",
),

    path("receipts/", views.receipt_list, name="receipt_list"),
]