from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("courses/", views.catalog, name="catalog"),
    path("courses/mine/", views.my_teaching, name="mine"),
    path("courses/create/", views.course_create, name="create"),
    path("courses/<int:pk>/", views.course_detail, name="detail"),
    path("courses/<int:pk>/edit/", views.course_edit, name="edit"),
    path("courses/<int:pk>/delete/", views.course_delete, name="delete"),
    path("courses/<int:pk>/manage/", views.course_manage, name="manage"),
    path("courses/<int:pk>/enroll/", views.enroll, name="enroll"),
    path("courses/<int:pk>/unenroll/", views.unenroll, name="unenroll"),
    path("courses/<int:pk>/students/", views.course_students, name="students"),
    path("courses/<int:pk>/students/<int:student_id>/remove/", views.student_remove, name="student_remove"),
    path("courses/<int:pk>/chapters/create/", views.chapter_create, name="chapter_create"),
    path("chapters/<int:pk>/edit/", views.chapter_edit, name="chapter_edit"),
    path("chapters/<int:pk>/delete/", views.chapter_delete, name="chapter_delete"),
    path("chapters/<int:pk>/move/<str:direction>/", views.chapter_move, name="chapter_move"),
    path("chapters/<int:pk>/lessons/create/", views.lesson_create, name="lesson_create"),
    path("lessons/<int:pk>/edit/", views.lesson_edit, name="lesson_edit"),
    path("lessons/<int:pk>/delete/", views.lesson_delete, name="lesson_delete"),
    path("lessons/<int:pk>/move/<str:direction>/", views.lesson_move, name="lesson_move"),
    path("lessons/<int:pk>/resources/add/", views.resource_add, name="resource_add"),
    path("resources/<int:pk>/delete/", views.resource_delete, name="resource_delete"),
    path("resources/<int:pk>/download/", views.resource_download, name="resource_download"),
    path("manage/categories/", views.category_list, name="categories"),
    path("manage/categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
]
