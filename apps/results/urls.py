from django.urls import path
from . import views

app_name = "results"

urlpatterns = [

    path(
        "",
        views.result_dashboard,
        name="dashboard",
    ),

    # Teacher result entry
    path(
        "teacher/entry/<int:assignment_id>/",
        views.teacher_result_entry,
        name="teacher_result_entry",
    ),

    # Admin publish/unpublish
    path(
        "sheet/<int:result_sheet_id>/toggle-publish/",
        views.toggle_result_publish,
        name="toggle_result_publish",
    ),

    path(
        "sheet/bulk-publish/",
        views.bulk_result_publish,
        name="bulk_result_publish",
    ),

    # Create/open result sheet
    path(
        "sheet/create/<int:assignment_id>/",
        views.create_result_sheet,
        name="create_result_sheet",
    ),

    # Edit
    path(
        "sheet/<int:result_sheet_id>/edit/",
        views.edit_result_sheet,
        name="edit_result_sheet",
    ),

    # View
    path(
        "sheet/<int:result_sheet_id>/",
        views.result_sheet,
        name="result_sheet",
    ),
    path(
    "sheet/<int:result_sheet_id>/toggle-publish/",
    views.toggle_publish,
    name="toggle_publish",
    ),

    path(
        "bulk-publish/",
        views.bulk_publish,
        name="bulk_publish",
    ),

    path( "class-teacher/<int:class_arm_id>/assessment/", views.class_teacher_assessment, name="class_teacher_assessment",),

    path( "domains/", views.domain_assessment_list, name="domain_assessment_list", ),

    path( "domains/create/", views.domain_assessment_create, name="domain_assessment_create",),
    path("domains/<int:pk>/edit/", views.domain_assessment_update, name="domain_assessment_update",),
    path( "class-teacher/student/<int:student_id>/assessment/", views.student_domain_assessment, name="student_domain_assessment",),
    path( "domain-assessment/<int:class_arm_id>/<int:term_id>/", views.domain_assessment, name="domain_assessment",),
    path( "class-teacher/<int:class_arm_id>/comments/", views.class_teacher_comment, name="class_teacher_comment", ),
    ]