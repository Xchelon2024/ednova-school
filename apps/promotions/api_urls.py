from django.urls import path
from . import api_views

app_name = "promotions_api"

urlpatterns = [
    path("transfer/", api_views.TransferDashboardAPIView.as_view(), name="dashboard"),
    path("transfer/process/", api_views.ProcessTransferAPIView.as_view(), name="process_transfer"),
    path("criteria/", api_views.CriteriaDashboardAPIView.as_view(), name="criteria_dashboard"),
    path("criteria/<int:class_arm_id>/", api_views.CriteriaDetailAPIView.as_view(), name="criteria_detail"),
    path("manage/<int:class_arm_id>/", api_views.BulkPromoteAPIView.as_view(), name="bulk_promote"),
]