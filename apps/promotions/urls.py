


from django.urls import path
from . import views

app_name = "promotions"

urlpatterns = [
    path("transfer/", views.StudentTransferDashboardView.as_view(), name="dashboard"),
    path("transfer/process/", views.ProcessStudentTransferView.as_view(), name="process_transfer"),
    path("criteria/<int:class_arm_id>/", views.SetPromotionCriteriaView.as_view(), name="set_criteria"),
    path("manage/<int:class_arm_id>/", views.BulkPromotionView.as_view(), name="bulk_promote"),
    # Base dashboard route to choose a class
    path('criteria/', views.promotion_criteria_dashboard, name='criteria_dashboard'),
    # Specific class criteria form route
    path('criteria/<int:class_arm_id>/', views.SetPromotionCriteriaView.as_view(), name='criteria_detail'),
]
