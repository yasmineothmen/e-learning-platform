from django.urls import path

from . import views

app_name = "communication"

urlpatterns = [
    path("courses/<int:course_id>/forum/", views.forum, name="forum"),
    path("courses/<int:course_id>/forum/new/", views.thread_create, name="thread_create"),
    path("forum/threads/<int:pk>/", views.thread_detail, name="thread"),
    path("forum/threads/<int:pk>/delete/", views.thread_delete, name="thread_delete"),
    path("forum/posts/<int:pk>/delete/", views.post_delete, name="post_delete"),
    path("messages/", views.inbox, name="inbox"),
    path("messages/sent/", views.sent, name="sent"),
    path("messages/compose/", views.compose, name="compose"),
    path("messages/<int:pk>/", views.message_detail, name="message"),
    path("messages/<int:pk>/delete/", views.message_delete, name="message_delete"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/<int:pk>/open/", views.notification_open, name="notification_open"),
    path("notifications/read-all/", views.notifications_read_all, name="notifications_read_all"),
]
