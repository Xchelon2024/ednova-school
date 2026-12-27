from django.urls import path
from . import api_views, scheme_api

app_name = "academics_api"

urlpatterns = [
    path("", api_views.AcademicsOverviewAPIView.as_view(), name="overview"),
    path("schemes/", scheme_api.SchemeListAPIView.as_view(), name="schemes"),
    path(
        "schemes/<int:term_id>/<int:class_id>/<int:subject_id>/",
        scheme_api.SchemeDetailAPIView.as_view(),
        name="scheme_detail",
    ),
    path("sessions/", api_views.SessionListCreateAPIView.as_view(), name="sessions"),
    path("sessions/<int:pk>/", api_views.SessionDetailAPIView.as_view(), name="session_detail"),
    path("terms/", api_views.TermListCreateAPIView.as_view(), name="terms"),
    path("terms/<int:pk>/", api_views.TermDetailAPIView.as_view(), name="term_detail"),
    path("classes/", api_views.ClassListCreateAPIView.as_view(), name="classes"),
    path("classes/<int:pk>/", api_views.ClassDetailAPIView.as_view(), name="class_detail"),
    path("arms/", api_views.ClassArmListCreateAPIView.as_view(), name="arms"),
    path("arms/<int:pk>/", api_views.ClassArmDetailAPIView.as_view(), name="arm_detail"),
    path("subjects/", api_views.SubjectListCreateAPIView.as_view(), name="subjects"),
    path("subjects/<int:pk>/", api_views.SubjectDetailAPIView.as_view(), name="subject_detail"),
    path(
        "class-subjects/bulk/",
        api_views.ClassSubjectBulkCreateAPIView.as_view(),
        name="class_subject_bulk",
    ),
    path(
        "class-subjects/<int:pk>/",
        api_views.ClassSubjectDetailAPIView.as_view(),
        name="class_subject_detail",
    ),
]