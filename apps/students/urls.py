from django.urls import path
app_name= 'students'

from .views import (
    admit_student,
    student_list,
    student_detail,
    student_dashboard,
    student_results,
    
    student_profile,
    student_update,
    bulk_upload_students,
    download_student_template,
)
app_name = "students"



urlpatterns = [

    path(
        "",
        student_list,
        name="student_list",
    ),

    path(
        "admission/", admit_student, name="student-admission",
    ),
    
    path("<int:pk>/", student_detail, name="student_detail",),
    path( "dashboard/", student_dashboard, name="dashboard",),
    path( "results/", student_results, name="results",),
    
    path( "profile/", student_profile, name="profile", ),
    path("<int:pk>/edit/", student_update, name="student_update",),
    path("bulk-upload/", bulk_upload_students, name="bulk_upload"),
    
    path( "bulk-upload/template/", download_student_template, name="download_template",
    ),
]


