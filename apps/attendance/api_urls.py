from django.urls import path

from . import api

app_name = "attendance_api"

urlpatterns = [
    path("overview/", api.overview_api, name="overview"),
    path("history/", api.history_api, name="history"),
    path("register/<int:arm_id>/", api.register_api, name="register"),
]
