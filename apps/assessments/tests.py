import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.assessments.models import Assignment, Choice, Grade, Question, Quiz, QuizAttempt, Submission
from apps.core.testing import PASSWORD, enroll, make_course, make_user, pdf_file

MEDIA = tempfile.mkdtemp()


class QuizBase(TestCase):
    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.student = make_user("stu")
        self.course = make_course(self.teacher)
        enroll(self.student, self.course)
        self.quiz = Quiz.objects.create(course=self.course, title="Q", max_attempts=2, is_published=True, answers_policy="never", passing_score=50)
        self.q1 = Question.objects.create(quiz=self.quiz, text="Single", qtype="single", points=2, order=1)
        self.c1a = Choice.objects.create(question=self.q1, text="ok", is_correct=True)
        self.c1b = Choice.objects.create(question=self.q1, text="ko")
        self.q2 = Question.objects.create(quiz=self.quiz, text="Multi", qtype="multiple", points=3, order=2)
        self.c2 = [Choice.objects.create(question=self.q2, text=t, is_correct=c) for t, c in (("a", True), ("b", True), ("c", False))]
        self.q3 = Question.objects.create(quiz=self.quiz, text="Texte", qtype="text", points=1, expected_answer="Paris|paris france", order=3)

    def login(self, u="stu"):
        self.client.login(username=u, password=PASSWORD)


class QuizTests(QuizBase):
    def answers(self, single, multi, text):
        return {f"q{self.q1.id}": single, f"q{self.q2.id}": multi, f"q{self.q3.id}": text}

    def test_perfect_score(self):
        self.login()
        r = self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1a.id, [self.c2[0].id, self.c2[1].id], "PARIS"))
        a = QuizAttempt.objects.get()
        self.assertRedirects(r, reverse("assessments:attempt_result", args=[a.pk]))
        self.assertEqual((a.score, a.max_score, a.percent), (6, 6, 100))

    def test_partial_multiple_is_all_or_nothing(self):
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1b.id, [self.c2[0].id], "Lyon"))
        self.assertEqual(QuizAttempt.objects.get().score, 0)

    def test_extra_wrong_choice_fails_multiple(self):
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1a.id, [c.id for c in self.c2], ""))
        self.assertEqual(QuizAttempt.objects.get().score, 2)

    def test_attempt_limit(self):
        self.login()
        url = reverse("assessments:quiz_take", args=[self.quiz.pk])
        for _ in range(3):
            self.client.post(url, self.answers(self.c1a.id, [], ""))
        self.assertEqual(QuizAttempt.objects.count(), 2)

    def test_due_date_blocks(self):
        self.quiz.due_date = timezone.now() - timedelta(hours=1)
        self.quiz.save()
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1a.id, [], ""))
        self.assertEqual(QuizAttempt.objects.count(), 0)

    def test_foreign_choice_ids_ignored(self):
        other_q = Question.objects.create(quiz=self.quiz, text="x", qtype="single", order=9)
        foreign = Choice.objects.create(question=other_q, text="f", is_correct=True)
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), {f"q{self.q1.id}": foreign.id})
        self.assertEqual(QuizAttempt.objects.get().score, 0)

    def test_correct_answers_hidden_by_policy(self):
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1a.id, [], ""))
        a = QuizAttempt.objects.get()
        r = self.client.get(reverse("assessments:attempt_result", args=[a.pk]))
        self.assertNotContains(r, "Bonne réponse")
        self.quiz.answers_policy = "after_submit"
        self.quiz.save()
        self.assertContains(self.client.get(reverse("assessments:attempt_result", args=[a.pk])), "Bonne réponse")

    def test_answers_after_due_policy(self):
        self.quiz.answers_policy = "after_due"
        self.quiz.due_date = timezone.now() + timedelta(days=1)
        self.quiz.save()
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1a.id, [], ""))
        a = QuizAttempt.objects.get()
        self.assertNotContains(self.client.get(reverse("assessments:attempt_result", args=[a.pk])), "Bonne réponse")
        self.quiz.due_date = timezone.now() - timedelta(minutes=1)
        self.quiz.save()
        self.assertContains(self.client.get(reverse("assessments:attempt_result", args=[a.pk])), "Bonne réponse")

    def test_take_page_does_not_leak_correct_answers(self):
        self.login()
        html = self.client.get(reverse("assessments:quiz_take", args=[self.quiz.pk])).content.decode()
        self.assertNotIn("is_correct", html)
        self.assertNotIn("Paris", html)

    def test_other_student_cannot_see_attempt(self):
        self.login()
        self.client.post(reverse("assessments:quiz_take", args=[self.quiz.pk]), self.answers(self.c1a.id, [], ""))
        a = QuizAttempt.objects.get()
        make_user("snoop")
        self.login("snoop")
        self.assertEqual(self.client.get(reverse("assessments:attempt_result", args=[a.pk])).status_code, 403)

    def test_unpublished_quiz_hidden_and_not_enrolled_blocked(self):
        self.quiz.is_published = False
        self.quiz.save()
        self.login()
        self.assertEqual(self.client.get(reverse("assessments:quiz_detail", args=[self.quiz.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("assessments:quiz_take", args=[self.quiz.pk])).status_code, 404)

    def test_teacher_question_validation(self):
        self.login("prof")
        url = reverse("assessments:question_add", args=[self.quiz.pk])
        base = {"text": "T", "qtype": "single", "points": 1, "expected_answer": "", "choices-TOTAL_FORMS": 3, "choices-INITIAL_FORMS": 0, "choices-MIN_NUM_FORMS": 0, "choices-MAX_NUM_FORMS": 1000}
        two_correct = {**base, "choices-0-text": "a", "choices-0-is_correct": "on", "choices-1-text": "b", "choices-1-is_correct": "on", "choices-2-text": ""}
        self.client.post(url, two_correct)
        self.assertEqual(self.quiz.questions.count(), 3)  # refusé : 2 bonnes réponses en choix unique
        good = {**base, "choices-0-text": "a", "choices-0-is_correct": "on", "choices-1-text": "b", "choices-2-text": ""}
        self.client.post(url, good)
        self.assertEqual(self.quiz.questions.count(), 4)

    def test_student_cannot_manage_quiz(self):
        self.login()
        self.assertEqual(self.client.get(reverse("assessments:question_add", args=[self.quiz.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("assessments:quiz_delete", args=[self.quiz.pk])).status_code, 403)


@override_settings(MEDIA_ROOT=MEDIA)
class AssignmentTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.student = make_user("stu")
        self.course = make_course(self.teacher)
        enroll(self.student, self.course)
        self.a = Assignment.objects.create(course=self.course, title="Devoir", instructions="Faire", max_grade=20, due_date=timezone.now() + timedelta(days=2))

    def login(self, u):
        self.client.login(username=u, password=PASSWORD)

    def submit(self, **extra):
        return self.client.post(reverse("assessments:assignment_detail", args=[self.a.pk]), {"text": "Ma réponse", **extra})

    def test_submit_and_resubmit(self):
        self.login("stu")
        self.submit()
        self.submit(text="Version 2")
        self.assertEqual(Submission.objects.count(), 1)
        self.assertEqual(Submission.objects.get().text, "Version 2")

    def test_empty_submission_rejected(self):
        self.login("stu")
        self.client.post(reverse("assessments:assignment_detail", args=[self.a.pk]), {"text": ""})
        self.assertEqual(Submission.objects.count(), 0)

    def test_invalid_file_rejected(self):
        self.login("stu")
        self.submit(file=SimpleUploadedFile("x.exe", b"MZ"))
        self.assertEqual(Submission.objects.count(), 0)
        self.submit(file=pdf_file())
        self.assertEqual(Submission.objects.count(), 1)

    def test_late_submission_closed_when_not_allowed(self):
        self.a.due_date = timezone.now() - timedelta(hours=1)
        self.a.allow_late = False
        self.a.save()
        self.login("stu")
        self.submit()
        self.assertEqual(Submission.objects.count(), 0)

    def test_late_flagged_when_allowed(self):
        self.login("stu")
        self.submit()
        Assignment.objects.filter(pk=self.a.pk).update(due_date=timezone.now() - timedelta(hours=1))
        self.assertTrue(Submission.objects.get().is_late)

    def test_grading_publication_and_visibility(self):
        self.login("stu")
        self.submit()
        sub = Submission.objects.get()
        self.login("prof")
        r = self.client.post(reverse("assessments:submission_grade", args=[sub.pk]), {"value": "15.5", "feedback": "Bien", "is_published": ""})
        self.assertEqual(Grade.objects.get().value, 15.5)
        self.login("stu")
        self.assertNotContains(self.client.get(reverse("assessments:my_grades")), "15,5")  # non publiée
        self.login("prof")
        self.client.post(reverse("assessments:publish_grades", args=[self.a.pk]))
        self.login("stu")
        self.assertContains(self.client.get(reverse("assessments:my_grades")), "15,5")
        from apps.communication.models import Notification
        self.assertTrue(Notification.objects.filter(user=self.student, kind="grade").exists())

    def test_grade_bounds(self):
        self.login("stu")
        self.submit()
        sub = Submission.objects.get()
        self.login("prof")
        self.client.post(reverse("assessments:submission_grade", args=[sub.pk]), {"value": "25", "feedback": ""})
        self.assertEqual(Grade.objects.count(), 0)

    def test_student_cannot_edit_after_grading_or_grade_themselves(self):
        self.login("stu")
        self.submit()
        sub = Submission.objects.get()
        self.assertEqual(self.client.post(reverse("assessments:submission_grade", args=[sub.pk]), {"value": "20"}).status_code, 403)
        self.login("prof")
        self.client.post(reverse("assessments:submission_grade", args=[sub.pk]), {"value": "10", "feedback": "", "is_published": "on"})
        self.login("stu")
        self.submit(text="Triche")
        self.assertEqual(Submission.objects.get().text, "Ma réponse")

    def test_submission_download_permissions(self):
        self.login("stu")
        self.submit(file=pdf_file())
        sub = Submission.objects.get()
        url = reverse("assessments:submission_download", args=[sub.pk])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        b"".join(r.streaming_content)
        r.close()
        make_user("snoop")
        self.login("snoop")
        self.assertEqual(self.client.get(url).status_code, 403)
        make_user("prof2", "teacher")
        self.login("prof2")
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_other_teacher_cannot_grade(self):
        self.login("stu")
        self.submit()
        make_user("prof2", "teacher")
        self.login("prof2")
        self.assertEqual(self.client.get(reverse("assessments:submission_grade", args=[Submission.objects.get().pk])).status_code, 403)
