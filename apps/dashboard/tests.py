from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import PASSWORD, enroll, make_course, make_user
from apps.courses.models import Lesson
from apps.learning.models import LessonProgress


class DashboardTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin1", "admin")
        self.teacher = make_user("prof", "teacher")
        self.coord = make_user("coord", "coordinator")
        self.student = make_user("stu")
        self.course = make_course(self.teacher, lessons=4)
        enroll(self.student, self.course)

    def login(self, u):
        self.client.login(username=u, password=PASSWORD)

    def test_each_role_gets_own_dashboard_and_others_are_forbidden(self):
        pages = {"admin1": "dashboard:admin", "prof": "dashboard:teacher", "coord": "dashboard:coordinator", "stu": "dashboard:student"}
        for user, own in pages.items():
            self.login(user)
            for u, name in pages.items():
                code = self.client.get(reverse(name)).status_code
                self.assertEqual(code, 200 if name == own else 403, f"{user} -> {name}")

    def test_student_dashboard_shows_real_progress(self):
        for ls in Lesson.objects.all()[:2]:
            LessonProgress.objects.create(student=self.student, lesson=ls, is_completed=True)
        self.login("stu")
        r = self.client.get(reverse("dashboard:student"))
        self.assertEqual(r.context["stats"]["done"], 2)
        self.assertEqual(r.context["items"][0]["pct"], 50)

    def test_admin_counts_match_database(self):
        self.login("admin1")
        r = self.client.get(reverse("dashboard:admin"))
        self.assertEqual(r.context["stats"]["students"], 1)
        self.assertEqual(r.context["stats"]["teachers"], 1)
        self.assertEqual(r.context["stats"]["courses"], 1)

    def test_coordinator_flags_low_progress(self):
        self.login("coord")
        r = self.client.get(reverse("dashboard:coordinator"))
        self.assertEqual(r.context["stats"]["low"], 1)
        for ls in Lesson.objects.all():
            LessonProgress.objects.create(student=self.student, lesson=ls, is_completed=True)
        self.assertEqual(self.client.get(reverse("dashboard:coordinator")).context["stats"]["low"], 0)


class ReportingTests(TestCase):
    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.other = make_user("prof2", "teacher")
        self.coord = make_user("coord", "coordinator")
        self.student = make_user("stu")
        self.course = make_course(self.teacher)
        enroll(self.student, self.course)

    def login(self, u):
        self.client.login(username=u, password=PASSWORD)

    def test_teacher_only_sees_own_course_report(self):
        self.login("prof")
        self.assertEqual(self.client.get(reverse("reporting:course", args=[self.course.pk])).status_code, 200)
        self.login("prof2")
        self.assertEqual(self.client.get(reverse("reporting:course", args=[self.course.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("reporting:export_course", args=[self.course.pk])).status_code, 403)

    def test_student_forbidden(self):
        self.login("stu")
        self.assertEqual(self.client.get(reverse("reporting:index")).status_code, 403)

    def test_csv_exports(self):
        self.login("coord")
        r = self.client.get(reverse("reporting:export_course", args=[self.course.pk]))
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Stu Test", r.content.decode("utf-8-sig"))
        r = self.client.get(reverse("reporting:export_students"))
        self.assertEqual(r.status_code, 200)

    def test_teacher_cannot_open_students_report(self):
        self.login("prof")
        self.assertEqual(self.client.get(reverse("reporting:students")).status_code, 403)


class DemoSmokeTest(TestCase):
    """Charge les données de démo puis ouvre chaque page principale avec chaque rôle."""

    def test_pages_render_for_all_roles(self):
        call_command("seed_demo", verbosity=0)
        from apps.accounts.models import User
        from apps.courses.models import Course
        from apps.assessments.models import Assignment, Quiz
        course = Course.objects.first()
        lesson = Lesson.objects.filter(chapter__course=course).first()
        quiz, assignment = Quiz.objects.first(), Assignment.objects.first()
        common = [reverse("dashboard:home"), reverse("courses:catalog"), reverse("courses:detail", args=[course.pk]), reverse("communication:inbox"),
                  reverse("communication:sent"), reverse("communication:compose"), reverse("communication:notifications"), reverse("accounts:profile"),
                  reverse("communication:forum", args=[course.pk]), reverse("learning:lesson", args=[lesson.pk]),
                  reverse("assessments:quiz_detail", args=[quiz.pk]), reverse("assessments:assignment_detail", args=[assignment.pk])]
        extra = {
            "admin": [reverse("accounts:user_list"), reverse("accounts:user_create"), reverse("core:settings"), reverse("courses:categories"), reverse("reporting:index"), reverse("reporting:students")],
            "teacher": [reverse("courses:mine"), reverse("courses:manage", args=[course.pk]), reverse("courses:students", args=[course.pk]), reverse("assessments:grading_queue"), reverse("reporting:index"), reverse("reporting:course", args=[course.pk]), reverse("assessments:quiz_results", args=[quiz.pk]), reverse("assessments:question_add", args=[quiz.pk]), reverse("courses:lesson_edit", args=[lesson.pk])],
            "student": [reverse("learning:my_courses"), reverse("assessments:my_grades")],
            "coordinator": [reverse("reporting:index"), reverse("reporting:students"), reverse("reporting:course", args=[course.pk])],
        }
        for role in ("admin", "teacher", "student", "coordinator"):
            user = User.objects.filter(role=role).first()
            if role == "teacher":
                user = course.teacher
            self.client.force_login(user)
            for url in extra[role]:
                r = self.client.get(url)
                self.assertEqual(r.status_code, 200, f"{role} {url} -> {r.status_code}")
            for url in common:
                r = self.client.get(url, follow=True)
                self.assertIn(r.status_code, (200, 403), f"{role} {url} -> {r.status_code}")
