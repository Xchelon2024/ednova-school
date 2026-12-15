from django.urls import path

from apps.accounts import api

app_name = "accounts_api"

urlpatterns = [
    path("me/", api.me_api, name="me"),
    path("login/", api.login_api, name="login"),
    path("logout/", api.logout_api, name="logout"),
]
