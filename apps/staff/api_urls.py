from django.urls import path

from . import api

app_name = "staff_api"

urlpatterns = [
    path("", api.staff_list_api, name="list"),
    path("options/", api.options_api, name="options"),
    path("admit/", api.admit_api, name="admit"),
    path("me/", api.my_page_api, name="me"),
    path("class-teachers/", api.class_teachers_api, name="class_teachers"),
    path("<int:pk>/", api.staff_detail_api, name="detail"),
    path("<int:pk>/form/", api.edit_data_api, name="edit_data"),
    path("<int:pk>/update/", api.update_api, name="update"),
    path("<int:pk>/subjects/", api.subjects_api, name="subjects"),
]
