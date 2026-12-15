from django.urls import path

from . import api, api_write

app_name = "students_api"

urlpatterns = [
    path("", api.student_list_api, name="list"),
    path("form-options/", api_write.form_options_api, name="form_options"),
    path("admit/", api_write.admit_api, name="admit"),
    path("bulk/preview/", api_write.bulk_preview_api, name="bulk_preview"),
    path("bulk/import/", api_write.bulk_import_api, name="bulk_import"),
    path("<int:pk>/", api.student_detail_api, name="detail"),
    path("<int:pk>/form/", api_write.edit_data_api, name="edit_data"),
    path("<int:pk>/update/", api_write.update_api, name="update"),
]
