from django.urls import path

from . import views

app_name = "assessments"

urlpatterns = [
    path("courses/<int:course_id>/quizzes/create/", views.quiz_create, name="quiz_create"),
    path("quizzes/<int:pk>/", views.quiz_detail, name="quiz_detail"),
    path("quizzes/<int:pk>/edit/", views.quiz_edit, name="quiz_edit"),
    path("quizzes/<int:pk>/delete/", views.quiz_delete, name="quiz_delete"),
    path("quizzes/<int:pk>/take/", views.quiz_take, name="quiz_take"),
    path("quizzes/<int:pk>/results/", views.quiz_results, name="quiz_results"),
    path("quizzes/<int:quiz_id>/questions/add/", views.question_edit, name="question_add"),
    path("questions/<int:pk>/edit/", views.question_edit, name="question_edit"),
    path("questions/<int:pk>/delete/", views.question_delete, name="question_delete"),
    path("attempts/<int:pk>/", views.attempt_result, name="attempt_result"),
    path("courses/<int:course_id>/assignments/create/", views.assignment_create, name="assignment_create"),
    path("assignments/<int:pk>/", views.assignment_detail, name="assignment_detail"),
    path("assignments/<int:pk>/edit/", views.assignment_edit, name="assignment_edit"),
    path("assignments/<int:pk>/delete/", views.assignment_delete, name="assignment_delete"),
    path("assignments/<int:pk>/file/", views.assignment_file, name="assignment_file"),
    path("assignments/<int:pk>/publish-grades/", views.publish_grades, name="publish_grades"),
    path("submissions/<int:pk>/download/", views.submission_download, name="submission_download"),
    path("submissions/<int:pk>/grade/", views.submission_grade, name="submission_grade"),
    path("grading/", views.grading_queue, name="grading_queue"),
    path("my-grades/", views.my_grades, name="my_grades"),
]
