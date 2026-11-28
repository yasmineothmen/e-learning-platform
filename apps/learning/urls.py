from django.urls import path

from . import views

app_name = "learning"

urlpatterns = [
    path("my-courses/", views.my_courses, name="my_courses"),
    path("lessons/<int:pk>/", views.lesson_view, name="lesson"),
    path("lessons/<int:pk>/complete/", views.lesson_complete, name="lesson_complete"),
]
