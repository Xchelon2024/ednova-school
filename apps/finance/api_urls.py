from django.urls import path
from . import api_views

app_name = "finance_api"

urlpatterns = [
    path("", api_views.FinanceOverviewAPIView.as_view(), name="overview"),
    path("fees/", api_views.FeeStructureListCreateAPIView.as_view(), name="fees"),
    path(
        "fees/<int:fee_structure_id>/generate/",
        api_views.GenerateInvoicesAPIView.as_view(),
        name="generate_invoices",
    ),
    path("invoices/", api_views.InvoiceListAPIView.as_view(), name="invoices"),
    path("invoice/<int:invoice_id>/", api_views.InvoiceDetailAPIView.as_view(), name="invoice_detail"),
    path(
        "invoice/<int:invoice_id>/payment/",
        api_views.RecordPaymentAPIView.as_view(),
        name="record_payment",
    ),
    path(
        "invoice/<int:invoice_id>/add-charge/",
        api_views.AddInvoiceChargeAPIView.as_view(),
        name="add_charge",
    ),
    path(
        "students/<int:student_id>/result-access/",
        api_views.ResultAccessControlAPIView.as_view(),
        name="result_access",
    ),


    path("receipts/", api_views.ReceiptListAPIView.as_view(), name="receipts"),
    path(
        "receipts/<int:receipt_id>/send-email/",
        api_views.ReceiptSendEmailAPIView.as_view(),
        name="receipt_send_email",
    ),

]