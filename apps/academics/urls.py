from django.urls import path

from . import views

app_name = "academics"

urlpatterns = [

    path(
        "sessions/",
        views.session_list,
        name="session_list",
    ),

    path(
        "sessions/create/",
        views.session_create,
        name="session_create",
    ),

    path(
        "sessions/<int:pk>/edit/",
        views.session_update,
        name="session_update",
    ),
    path(
            "academic_class/",
            views.academic_class_list,
            name="academic_class_list",
        ),
    path(
            "academic_class/create/",
            views.academic_class_create,
            name="academic_class_create",
        ),
    path(
            "academic_class/<int:pk>/edit/",
            views.academic_class_update,
            name="academic_class_update",
        ),
    path( "subject/", views.subject_list, name="subject_list",),
    path( "subject/create/", views.subject_create, name="subject_create",),
    path( "subject/<int:pk>/edit/", views.subject_update, name="subject_update",),
    path( "terms/", views.term_list, name="term_list", ),
    path( "terms/create/", views.term_create, name="term_create", ),
    path( "terms/<int:pk>/edit/", views.term_update, name="term_update",),
    path( "classarm/", views.classarm_list, name="classarm_list",),
    path( "classarm/create/", views.classarm_create, name="classarm_create",),
    path( "classarm/<int:pk>/edit/", views.classarm_update, name="classarm_update",),
    path( "class-subjects/", views.class_subject_list, name="class_subject_list",),
    path( "class-subjects/create/", views.class_subject_create, name="class_subject_create", ),
    path( "class-subjects/<int:pk>/edit/", views.class_subject_update, name="class_subject_update", ),

    path("class-subjects/<int:pk>/toggle-status/", views.class_subject_toggle_status, name="class_subject_toggle_status"),
    path("class-subjects/<int:pk>/delete/", views.class_subject_delete, name="class_subject_delete"),
]
