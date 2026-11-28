from django.urls import path

from . import views

app_name = "reporting"

urlpatterns = [
    path("reports/", views.index, name="index"),
    path("reports/course/<int:pk>/", views.course_report, name="course"),
    path("reports/course/<int:pk>/export.csv", views.export_course, name="export_course"),
    path("reports/students/", views.students_report, name="students"),
    path("reports/students/export.csv", views.export_students, name="export_students"),
]
