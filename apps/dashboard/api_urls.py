from django.urls import path

from . import api_views, student_api

app_name = "dashboard_api"

urlpatterns = [
    path("overview/", api_views.DashboardOverviewAPIView.as_view(), name="overview"),
    path("student/", student_api.StudentDashboardAPIView.as_view(), name="student"),
    path("student/scheme/<int:subject_id>/", student_api.StudentSchemeAPIView.as_view(), name="student_scheme"),
]
