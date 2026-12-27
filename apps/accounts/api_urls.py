from django.urls import path

from apps.accounts import api

from apps.accounts import api, google_auth

app_name = "accounts_api"

urlpatterns = [
    path("me/", api.me_api, name="me"),
    path("login/", api.login_api, name="login"),
    path("logout/", api.logout_api, name="logout"),
    path("change-password/", api.change_password_api, name="change_password"),
    path("google/start/", google_auth.google_start, name="google_start"),
    path("google/callback/", google_auth.google_callback, name="google_callback"),
]
