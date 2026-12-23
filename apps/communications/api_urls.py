from django.urls import path

from . import api_views, staff_messages

app_name = "communications_api"

urlpatterns = [
    # admin <-> teacher messages (put these first)
    path("staff/", staff_messages.inbox_api, name="staff_inbox"),
    path("staff/unread/", staff_messages.unread_api, name="staff_unread"),
    path("staff/new/", staff_messages.new_api, name="staff_new"),
    path("staff/<int:thread_id>/", staff_messages.thread_api, name="staff_thread"),
    path("staff/<int:thread_id>/toggle-status/", staff_messages.toggle_api, name="staff_toggle"),
    # existing admin <-> student messages
    path("", api_views.InboxAPIView.as_view(), name="inbox"),
    path("new/", api_views.CreateThreadAPIView.as_view(), name="create_thread"),
    path("<int:thread_id>/", api_views.ThreadDetailAPIView.as_view(), name="thread_detail"),
    path("<int:thread_id>/toggle-status/", api_views.ToggleThreadStatusAPIView.as_view(), name="toggle_thread_status"),
]
