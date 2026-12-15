

from django.urls import path
from apps.accounts import views
from django.shortcuts import redirect

app_name = "accounts"

urlpatterns = [
    path("", lambda request: redirect("accounts:login")),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("users/<int:user_id>/edit/", views.edit_user_view, name="edit_user"),
    path("users/<int:user_id>/reset-password/", views.reset_user_default_password_view, name="reset_default_password"),
    path("change-password/", views.change_password_view, name="change_password"),
]

