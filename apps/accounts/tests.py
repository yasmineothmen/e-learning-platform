from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import PlatformSettings
from apps.core.testing import PASSWORD, make_user


class AuthTests(TestCase):
    def test_register_creates_student_only(self):
        data = {"first_name": "A", "last_name": "B", "username": "newbie", "email": "n@x.com", "password1": PASSWORD, "password2": PASSWORD, "role": "admin"}
        self.client.post(reverse("accounts:register"), data)
        user = User.objects.get(username="newbie")
        self.assertEqual(user.role, "student")  # le rôle ne peut pas être imposé
        self.assertFalse(user.is_superuser)
        self.assertNotEqual(user.password, PASSWORD)  # mot de passe haché

    def test_register_closed(self):
        s = PlatformSettings.load()
        s.allow_registration = False
        s.save()
        r = self.client.get(reverse("accounts:register"))
        self.assertRedirects(r, reverse("accounts:login"))

    def test_login_redirects_by_role(self):
        for role, name in [("student", "student"), ("teacher", "teacher"), ("admin", "admin"), ("coordinator", "coordinator")]:
            make_user(f"u_{role}", role)
            self.client.logout()
            self.client.post(reverse("accounts:login"), {"username": f"u_{role}", "password": PASSWORD})
            r = self.client.get(reverse("dashboard:home"))
            self.assertRedirects(r, reverse(f"dashboard:{name}"))

    def test_bad_login_shows_error(self):
        make_user("x")
        r = self.client.post(reverse("accounts:login"), {"username": "x", "password": "nope"})
        self.assertContains(r, "Saisissez un nom")

    def test_protected_pages_require_login(self):
        for name in ("dashboard:home", "courses:catalog", "accounts:profile", "communication:inbox"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn("/login/", r["Location"])

    def test_inactive_user_cannot_login(self):
        u = make_user("gone")
        u.is_active = False
        u.save()
        self.client.post(reverse("accounts:login"), {"username": "gone", "password": PASSWORD})
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 302)

    def test_superuser_gets_admin_role(self):
        u = User.objects.create_superuser("root", "root@x.com", PASSWORD)
        self.assertEqual(u.role, "admin")


class AdminManagementTests(TestCase):
    def setUp(self):
        self.admin = make_user("boss", "admin")
        self.client.login(username="boss", password=PASSWORD)

    def test_admin_creates_teacher(self):
        data = {"first_name": "T", "last_name": "T", "username": "teach", "email": "t@x.com", "password1": PASSWORD, "password2": PASSWORD, "role": "teacher"}
        self.client.post(reverse("accounts:user_create"), data)
        self.assertEqual(User.objects.get(username="teach").role, "teacher")

    def test_admin_toggles_and_cannot_disable_self(self):
        s = make_user("stu")
        self.client.post(reverse("accounts:user_toggle", args=[s.pk]))
        s.refresh_from_db()
        self.assertFalse(s.is_active)
        self.client.post(reverse("accounts:user_toggle", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_admin_cannot_demote_self(self):
        r = self.client.post(reverse("accounts:user_edit", args=[self.admin.pk]), {"first_name": "a", "last_name": "b", "username": "boss", "email": "boss@test.local", "role": "student", "is_active": "on"})
        self.assertEqual(r.status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, "admin")

    def test_delete_teacher_with_courses_is_blocked(self):
        from apps.core.testing import make_course
        t = make_user("prof", "teacher")
        make_course(t)
        self.client.post(reverse("accounts:user_delete", args=[t.pk]))
        self.assertTrue(User.objects.filter(pk=t.pk).exists())

    def test_non_admin_forbidden(self):
        for role in ("student", "teacher", "coordinator"):
            make_user(f"n_{role}", role)
            self.client.login(username=f"n_{role}", password=PASSWORD)
            self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
            self.assertEqual(self.client.get(reverse("core:settings")).status_code, 403)
