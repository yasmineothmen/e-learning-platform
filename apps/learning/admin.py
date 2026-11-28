from django.contrib import admin

from .models import Activity, LessonProgress

admin.site.register(LessonProgress)
admin.site.register(Activity)
