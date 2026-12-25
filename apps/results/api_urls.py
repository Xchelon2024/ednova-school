from django.urls import path
from . import api_views

app_name = "results_api"

urlpatterns = [
    path("", api_views.ResultsOverviewAPIView.as_view(), name="overview"),
    path(
        "sheet/create/<int:assignment_id>/",
        api_views.OpenResultSheetAPIView.as_view(),
        name="open_sheet",
    ),
    path(
        "sheet/<int:result_sheet_id>/",
        api_views.ResultSheetDetailAPIView.as_view(),
        name="sheet_detail",
    ),
    path(
        "sheet/<int:result_sheet_id>/import/",
        api_views.ResultSheetImportAPIView.as_view(),
        name="sheet_import",
    ),
    path(
        "sheet/<int:result_sheet_id>/toggle-publish/",
        api_views.TogglePublishAPIView.as_view(),
        name="toggle_publish",
    ),
    path("bulk-publish/", api_views.BulkPublishAPIView.as_view(), name="bulk_publish"),
    path("domains/", api_views.DomainAssessmentListAPIView.as_view(), name="domains"),
    path(
        "domains/<int:pk>/",
        api_views.DomainAssessmentUpdateAPIView.as_view(),
        name="domain_update",
    ),
    path(
        "class-teacher/<int:class_arm_id>/",
        api_views.ClassTeacherAssessmentAPIView.as_view(),
        name="class_teacher",
    ),
]