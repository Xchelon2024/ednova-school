from django.urls import path
from . import views

app_name = "attendance"

urlpatterns = [
    
    path("class/<int:class_arm_id>/", views.attendance_register, name="register"),
    path("history/", views.attendance_history, name="history"),
]
