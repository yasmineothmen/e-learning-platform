from django.test import TestCase
from django.urls import reverse

from apps.core.testing import PASSWORD, enroll, make_course, make_user
from apps.courses.models import Lesson
from apps.learning.models import LessonProgress
from apps.learning.services import progress_rows, student_progress


class ProgressTests(TestCase):
    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.student = make_user("stu")
        self.course = make_course(self.teacher, lessons=4)
        enroll(self.student, self.course)
        self.lessons = list(Lesson.objects.filter(chapter__course=self.course))
        self.client.login(username="stu", password=PASSWORD)

    def test_progress_is_computed_from_completed_lessons(self):
        self.assertEqual(student_progress(self.student, [self.course])[self.course.id]["pct"], 0)
        self.client.post(reverse("learning:lesson_complete", args=[self.lessons[0].pk]))
        self.client.post(reverse("learning:lesson_complete", args=[self.lessons[1].pk]))
        info = student_progress(self.student, [self.course])[self.course.id]
        self.assertEqual((info["done"], info["total"], info["pct"]), (2, 4, 50))

    def test_viewing_does_not_complete(self):
        self.client.get(reverse("learning:lesson", args=[self.lessons[0].pk]))
        self.assertTrue(LessonProgress.objects.filter(student=self.student, is_completed=False).exists())
        self.assertEqual(student_progress(self.student, [self.course])[self.course.id]["pct"], 0)

    def test_complete_is_idempotent_and_undoable(self):
        url = reverse("learning:lesson_complete", args=[self.lessons[0].pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(student_progress(self.student, [self.course])[self.course.id]["done"], 1)
        self.client.post(url, {"action": "undo"})
        self.assertEqual(student_progress(self.student, [self.course])[self.course.id]["done"], 0)

    def test_full_completion_is_100(self):
        for ls in self.lessons:
            self.client.post(reverse("learning:lesson_complete", args=[ls.pk]))
        self.assertEqual(student_progress(self.student, [self.course])[self.course.id]["pct"], 100)

    def test_non_enrolled_cannot_complete(self):
        other = make_user("other")
        self.client.login(username="other", password=PASSWORD)
        r = self.client.post(reverse("learning:lesson_complete", args=[self.lessons[0].pk]))
        self.assertEqual(r.status_code, 403)
        self.assertFalse(LessonProgress.objects.filter(student=other).exists())

    def test_added_lesson_lowers_percentage(self):
        for ls in self.lessons:
            self.client.post(reverse("learning:lesson_complete", args=[ls.pk]))
        Lesson.objects.create(chapter=self.course.chapters.first(), title="Nouvelle", order=9)
        rows = progress_rows(courses=[self.course])
        self.assertEqual(rows[0]["pct"], 80)
