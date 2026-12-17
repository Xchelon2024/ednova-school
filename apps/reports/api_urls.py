from django.urls import path
from . import api_views

urlpatterns = [
    path("", api_views.ReportsMetadataAPIView.as_view(), name="reports_api_metadata"),
    
]