from django.contrib import admin

from .models import Category, Chapter, Course, Enrollment, Lesson, Resource

admin.site.register(Category)
admin.site.register(Course)
admin.site.register(Enrollment)
admin.site.register(Chapter)
admin.site.register(Lesson)
admin.site.register(Resource)
