from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("schools/", views.school_list, name="school_list"),
    path("schools/add/", views.school_create, name="school_create"),
    path("schools/<int:pk>/edit/", views.school_update, name="school_update"),
    path("schools/<int:pk>/delete/", views.school_delete, name="school_delete"),
]