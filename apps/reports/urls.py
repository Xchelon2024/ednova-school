from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path(
        "student/<int:student_id>/",
        views.student_report,
        name="student_report",
    ),
    path(
        "student_personal/<int:student_id>/",
        views.student_report,
        name="student_report_personal",
    ),

   
    path(
        "dashboard/",
        views.report_card_dashboard,
        name="report_card_dashboard",
    ),
    path(
        "dashboard/<int:student_id>/toggle-access/",
        views.toggle_result_access,
        name="toggle_result_access",
    ),

    path(
    'reports/class-arm/<int:class_arm_id>/session/<int:session_id>/term/<int:term_id>/bulk-pdf/',  views.generate_bulk_class_report_pdf, name='bulk_class_report_pdf'),
    
    path(
        "reports/annual/<int:student_id>/<int:session_id>/",
        views.AnnualReportCardView.as_view(),
        name="annual_report",
    ),
     # Admin / general route
    path("student/<int:student_id>/", views.student_report, name="student_report"),
     # Dedicated Teacher-isolated route
    path("teacher/student/<int:student_id>/", views.teacher_student_report, name="teacher_student_report"),
    path("my-class/students/", views.class_teacher_students, name="class_teacher_students"),
    path(
    "class-arm/<int:class_arm_id>/bulk-access/",
    views.bulk_toggle_result_access,
    name="bulk_toggle_result_access",
),

]

