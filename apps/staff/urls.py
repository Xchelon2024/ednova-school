from django.urls import path

from .views import (
    admit_staff,
    staff_list,
    staff_detail,
    assign_subjects,
    teacher_dashboard,
    staff_update,
    assign_class_teacher,
    class_teacher_dashboard,
    class_teacher_students,
    take_class_attendance,
    
)

app_name = "staff"

urlpatterns = [
    path("", staff_list, name="list"),
    path("admission/", admit_staff, name="admission"),
    path("<int:pk>/", staff_detail, name="detail"),
    path("<int:pk>/assign-subjects/", assign_subjects, name="assign_subjects"),
    path( "<int:pk>/edit/", staff_update, name="update",),
    path( "dashboard/", teacher_dashboard, name="teacher_dashboard",),
    path( "class-teachers/", assign_class_teacher, name="class_teacher_list",),
    path( "class-teacher/dashboard/", class_teacher_dashboard, name="class_teacher_dashboard",),
    path( "class-teacher/students/", class_teacher_students, name="class_teacher_students",),
    path( "class-teacher/attendance/", take_class_attendance, name="take_class_attendance",

),

    ]