from django.urls import path

from . import api

app_name = "staff_attendance_api"

urlpatterns = [
    path("today/", api.today_api, name="today"),
    path("clock-in/", api.clock_in_api, name="clock_in"),
    path("clock-out/", api.clock_out_api, name="clock_out"),
    path("month/", api.month_api, name="month"),
    path("fix/", api.fix_api, name="fix"),
]
