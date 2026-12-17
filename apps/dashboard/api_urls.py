from django.urls import path

from . import api_views

app_name = "dashboard_api"

urlpatterns = [
    path("overview/", api_views.DashboardOverviewAPIView.as_view(), name="overview"),
]
