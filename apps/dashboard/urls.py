from django.urls import path
from .views import dashboard, teacher_dashboard

urlpatterns = [
    path("", dashboard, name="dashboard"),
    path( "teacher/", teacher_dashboard, name="teacher_dashboard",),
]