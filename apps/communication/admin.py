from django.contrib import admin

from .models import ForumPost, ForumThread, Message, Notification

for m in (ForumThread, ForumPost, Message, Notification):
    admin.site.register(m)
