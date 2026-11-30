from django.urls import path
from . import views

app_name = "communications"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("new/", views.create_thread, name="create_thread"),
    path("<int:thread_id>/", views.thread_detail, name="thread_detail"),
    path("<int:thread_id>/toggle-status/", views.toggle_thread_status, name="toggle_thread_status"),
]
