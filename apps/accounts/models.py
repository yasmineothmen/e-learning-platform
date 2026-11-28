from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.utils import secure_path


def avatar_path(instance, filename):
    return secure_path("avatars", filename)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrateur"
        TEACHER = "teacher", "Enseignant"
        STUDENT = "student", "Étudiant"
        COORDINATOR = "coordinator", "Responsable pédagogique"

    email = models.EmailField("adresse e-mail", unique=True)
    role = models.CharField("rôle", max_length=20, choices=Role.choices, default=Role.STUDENT, db_index=True)

    def save(self, *args, **kwargs):
        # Un superuser créé en ligne de commande est toujours administrateur.
        if self.is_superuser:
            self.role = self.Role.ADMIN
        # Les droits Django Admin découlent du rôle (jamais choisis par l'utilisateur).
        self.is_staff = self.is_superuser = self.role == self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_teacher(self):
        return self.role == self.Role.TEACHER

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_coordinator(self):
        return self.role == self.Role.COORDINATOR

    def __str__(self):
        return self.display_name


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    avatar = models.ImageField("photo", upload_to=avatar_path, blank=True)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    bio = models.TextField("présentation", max_length=600, blank=True)

    def __str__(self):
        return f"Profil de {self.user}"
