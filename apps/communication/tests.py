from django.test import TestCase
from django.urls import reverse

from apps.communication.models import ForumThread, Message, Notification
from apps.communication.services import allowed_recipients
from apps.core.testing import PASSWORD, enroll, make_course, make_user


class ForumTests(TestCase):
    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.student = make_user("stu")
        self.outsider = make_user("out")
        self.coord = make_user("coord", "coordinator")
        self.course = make_course(self.teacher)
        enroll(self.student, self.course)

    def login(self, u):
        self.client.login(username=u, password=PASSWORD)

    def test_enrolled_student_posts_and_teacher_replies(self):
        self.login("stu")
        self.client.post(reverse("communication:thread_create", args=[self.course.pk]), {"title": "Question", "content": "Aide ?"})
        t = ForumThread.objects.get()
        self.assertEqual(t.posts.count(), 1)
        self.assertTrue(Notification.objects.filter(user=self.teacher).exists())
        self.login("prof")
        self.client.post(reverse("communication:thread", args=[t.pk]), {"content": "Voici"})
        self.assertEqual(t.posts.count(), 2)
        self.assertTrue(Notification.objects.filter(user=self.student, kind="forum").exists())

    def test_outsiders_blocked(self):
        self.login("out")
        self.assertEqual(self.client.get(reverse("communication:forum", args=[self.course.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("communication:thread_create", args=[self.course.pk]), {"title": "x", "content": "y"}).status_code, 403)

    def test_coordinator_read_only(self):
        self.login("coord")
        self.assertEqual(self.client.get(reverse("communication:forum", args=[self.course.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("communication:thread_create", args=[self.course.pk])).status_code, 403)

    def test_posts_are_escaped(self):
        self.login("stu")
        self.client.post(reverse("communication:thread_create", args=[self.course.pk]), {"title": "XSS", "content": "<script>alert(1)</script>"})
        r = self.client.get(reverse("communication:thread", args=[ForumThread.objects.get().pk]))
        self.assertNotContains(r, "<script>alert(1)</script>")

    def test_student_cannot_delete_others_thread(self):
        self.login("stu")
        self.client.post(reverse("communication:thread_create", args=[self.course.pk]), {"title": "A", "content": "b"})
        t = ForumThread.objects.get()
        other = make_user("stu2")
        enroll(other, self.course)
        self.login("stu2")
        self.assertEqual(self.client.post(reverse("communication:thread_delete", args=[t.pk])).status_code, 403)


class MessageTests(TestCase):
    def setUp(self):
        self.teacher = make_user("prof", "teacher")
        self.student = make_user("stu")
        self.stranger = make_user("stranger")
        self.course = make_course(self.teacher)
        enroll(self.student, self.course)

    def login(self, u):
        self.client.login(username=u, password=PASSWORD)

    def test_send_read_and_notify(self):
        self.login("stu")
        self.client.post(reverse("communication:compose"), {"recipient": self.teacher.pk, "subject": "Salut", "body": "Question"})
        m = Message.objects.get()
        self.assertIsNone(m.read_at)
        self.assertTrue(Notification.objects.filter(user=self.teacher, kind="message").exists())
        self.login("prof")
        self.client.get(reverse("communication:message", args=[m.pk]))
        m.refresh_from_db()
        self.assertIsNotNone(m.read_at)

    def test_confidentiality(self):
        m = Message.objects.create(sender=self.student, recipient=self.teacher, subject="S", body="Secret")
        self.login("stranger")
        self.assertEqual(self.client.get(reverse("communication:message", args=[m.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("communication:message_delete", args=[m.pk])).status_code, 403)

    def test_recipient_restrictions(self):
        self.assertIn(self.teacher, allowed_recipients(self.student))
        self.assertNotIn(self.stranger, allowed_recipients(self.student))
        self.login("stu")
        self.client.post(reverse("communication:compose"), {"recipient": self.stranger.pk, "subject": "x", "body": "y"})
        self.assertEqual(Message.objects.count(), 0)

    def test_teacher_can_write_to_own_students_only(self):
        self.assertIn(self.student, allowed_recipients(self.teacher))
        self.assertNotIn(self.stranger, allowed_recipients(self.teacher))

    def test_delete_is_per_side(self):
        m = Message.objects.create(sender=self.student, recipient=self.teacher, subject="S", body="b")
        self.login("prof")
        self.client.post(reverse("communication:message_delete", args=[m.pk]))
        m.refresh_from_db()
        self.assertTrue(m.deleted_by_recipient)
        self.assertFalse(m.deleted_by_sender)


class NotificationTests(TestCase):
    def test_open_marks_read_and_isolation(self):
        a, b = make_user("a"), make_user("b")
        n = Notification.objects.create(user=a, message="Hello", url="/dashboard/")
        self.client.login(username="b", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("communication:notification_open", args=[n.pk])).status_code, 404)
        self.client.login(username="a", password=PASSWORD)
        r = self.client.get(reverse("communication:notification_open", args=[n.pk]))
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)
        n.refresh_from_db()
        self.assertTrue(n.is_read)
