"""Fabriques utilisées par les tests."""
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import User
from apps.courses.models import Chapter, Course, Enrollment, Lesson

PASSWORD = "Test-pass-123!"


def make_user(username, role="student", **kw):
    return User.objects.create_user(username=username, email=f"{username}@test.local", password=PASSWORD, role=role, first_name=username.title(), last_name="Test", **kw)


def make_course(teacher, title="Cours test", status="published", lessons=3):
    course = Course.objects.create(teacher=teacher, title=title, description="Description", status=status)
    chapter = Chapter.objects.create(course=course, title="Chapitre 1", order=1)
    for i in range(lessons):
        Lesson.objects.create(chapter=chapter, title=f"Leçon {i + 1}", order=i + 1, content="Contenu")
    return course


def enroll(student, course):
    return Enrollment.objects.create(student=student, course=course)


def pdf_file(name="doc.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test content", content_type="application/pdf")
