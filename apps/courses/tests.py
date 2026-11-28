from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
import shutil
import tempfile

from apps.courses.models import Chapter, Course, Enrollment, Lesson, Resource
from apps.core.models import PlatformSettings
from apps.core.testing import PASSWORD, enroll, make_course, make_user, pdf_file

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class CourseTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.other = make_user("prof2", "teacher")
        self.student = make_user("stu")
        self.course = make_course(self.teacher)

    def login(self, u):
        self.client.login(username=u, password=PASSWORD)

    def test_teacher_creates_course(self):
        self.login("prof")
        r = self.client.post(reverse("courses:create"), {"title": "Nouveau", "description": "D", "level": "beginner", "status": "draft"})
        c = Course.objects.get(title="Nouveau")
        self.assertRedirects(r, reverse("courses:manage", args=[c.pk]))
        self.assertEqual(c.teacher, self.teacher)

    def test_student_cannot_create_course(self):
        self.login("stu")
        self.assertEqual(self.client.get(reverse("courses:create")).status_code, 403)

    def test_other_teacher_cannot_edit_or_delete(self):
        self.login("prof2")
        self.assertEqual(self.client.get(reverse("courses:edit", args=[self.course.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("courses:delete", args=[self.course.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("courses:manage", args=[self.course.pk])).status_code, 403)
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())

    def test_chapter_and_lesson_reorder(self):
        self.login("prof")
        ch = self.course.chapters.first()
        l1, l2, l3 = ch.lessons.all()
        self.client.post(reverse("courses:lesson_move", args=[l3.pk, "up"]))
        self.assertEqual([l.pk for l in ch.lessons.all()], [l1.pk, l3.pk, l2.pk])
        self.client.post(reverse("courses:chapter_create", args=[self.course.pk]), {"title": "Chapitre 2"})
        self.assertEqual(self.course.chapters.count(), 2)

    def test_enroll_flow(self):
        self.login("stu")
        self.client.post(reverse("courses:enroll", args=[self.course.pk]))
        self.assertTrue(Enrollment.objects.filter(student=self.student, course=self.course).exists())
        self.client.post(reverse("courses:enroll", args=[self.course.pk]))  # idempotent
        self.assertEqual(Enrollment.objects.count(), 1)

    def test_enrollment_can_be_disabled(self):
        s = PlatformSettings.load()
        s.allow_self_enrollment = False
        s.save()
        self.login("stu")
        self.client.post(reverse("courses:enroll", args=[self.course.pk]))
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_draft_course_hidden_from_students(self):
        draft = make_course(self.teacher, "Brouillon", status="draft")
        self.login("stu")
        self.assertEqual(self.client.get(reverse("courses:detail", args=[draft.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("courses:catalog")), "Brouillon")

    def test_lesson_requires_enrollment(self):
        lesson = Lesson.objects.first()
        self.login("stu")
        self.assertEqual(self.client.get(reverse("learning:lesson", args=[lesson.pk])).status_code, 403)
        enroll(self.student, self.course)
        self.assertEqual(self.client.get(reverse("learning:lesson", args=[lesson.pk])).status_code, 200)

    def test_resource_upload_validation_and_private_download(self):
        lesson = Lesson.objects.first()
        self.login("prof")
        bad = SimpleUploadedFile("evil.exe", b"MZ....", content_type="application/octet-stream")
        self.client.post(reverse("courses:resource_add", args=[lesson.pk]), {"title": "x", "kind": "file", "file": bad})
        self.assertEqual(Resource.objects.count(), 0)
        fake_pdf = SimpleUploadedFile("fake.pdf", b"not a pdf at all", content_type="application/pdf")
        self.client.post(reverse("courses:resource_add", args=[lesson.pk]), {"title": "x", "kind": "file", "file": fake_pdf})
        self.assertEqual(Resource.objects.count(), 0)
        self.client.post(reverse("courses:resource_add", args=[lesson.pk]), {"title": "Cours PDF", "kind": "file", "file": pdf_file()})
        res = Resource.objects.get()
        self.assertNotIn("doc", res.file.name)  # nom aléatoire
        # accès au téléchargement
        self.client.logout()
        self.assertEqual(self.client.get(reverse("courses:resource_download", args=[res.pk])).status_code, 302)  # anonyme -> login
        self.login("stu")
        self.assertEqual(self.client.get(reverse("courses:resource_download", args=[res.pk])).status_code, 403)  # non inscrit
        enroll(self.student, self.course)
        r = self.client.get(reverse("courses:resource_download", args=[res.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        b"".join(r.streaming_content)
        r.close()

    def test_private_media_not_served_publicly(self):
        self.assertEqual(self.client.get("/media/resources/1/x.pdf").status_code, 404)
        self.assertEqual(self.client.get("/media/submissions/1/x.pdf").status_code, 404)
        self.assertEqual(self.client.get("/media/covers/../../db.sqlite3").status_code, 404)

    def test_link_resource_requires_url(self):
        lesson = Lesson.objects.first()
        self.login("prof")
        self.client.post(reverse("courses:resource_add", args=[lesson.pk]), {"title": "Lien", "kind": "link"})
        self.assertEqual(Resource.objects.count(), 0)
        self.client.post(reverse("courses:resource_add", args=[lesson.pk]), {"title": "Lien", "kind": "link", "url": "https://example.com"})
        self.assertEqual(Resource.objects.count(), 1)

    def test_teacher_adds_student_and_removes(self):
        self.login("prof")
        self.client.post(reverse("courses:students", args=[self.course.pk]), {"student": self.student.pk})
        self.assertEqual(Enrollment.objects.count(), 1)
        self.client.post(reverse("courses:student_remove", args=[self.course.pk, self.student.pk]))
        self.assertEqual(Enrollment.objects.count(), 0)
