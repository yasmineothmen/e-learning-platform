import os

from django.conf import settings
from django.db import models
from django.utils.text import slugify

from apps.core.utils import secure_path
from apps.core.validators import validate_cover_size, validate_resource_file


def cover_path(instance, filename):
    return secure_path("covers", filename)


def resource_path(instance, filename):
    return secure_path(f"resources/{instance.lesson.chapter.course_id}", filename)


class Category(models.Model):
    name = models.CharField("nom", max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "catégorie"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name) or "categorie"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Course(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Débutant"
        INTERMEDIATE = "intermediate", "Intermédiaire"
        ADVANCED = "advanced", "Avancé"

    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publié"
        ARCHIVED = "archived", "Archivé"

    title = models.CharField("titre", max_length=150)
    description = models.TextField("description")
    cover = models.ImageField("image de couverture", upload_to=cover_path, blank=True, validators=[validate_cover_size])
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="taught_courses", verbose_name="enseignant")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="courses", verbose_name="catégorie")
    level = models.CharField("niveau", max_length=20, choices=Level.choices, default=Level.BEGINNER)
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    students = models.ManyToManyField(settings.AUTH_USER_MODEL, through="Enrollment", related_name="enrolled_courses")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_published(self):
        return self.status == self.Status.PUBLISHED


class Enrollment(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-enrolled_at"]
        constraints = [models.UniqueConstraint(fields=["student", "course"], name="unique_enrollment")]

    def __str__(self):
        return f"{self.student} → {self.course}"


class Chapter(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="chapters")
    title = models.CharField("titre", max_length=150)
    description = models.CharField("description", max_length=300, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class Lesson(models.Model):
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField("titre", max_length=150)
    content = models.TextField("contenu", blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    @property
    def course(self):
        return self.chapter.course


class Resource(models.Model):
    class Kind(models.TextChoices):
        FILE = "file", "Document / fichier"
        VIDEO = "video", "Vidéo"
        LINK = "link", "Lien externe"

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="resources")
    title = models.CharField("titre", max_length=150)
    kind = models.CharField("type", max_length=10, choices=Kind.choices, default=Kind.FILE)
    file = models.FileField("fichier", upload_to=resource_path, blank=True, validators=[validate_resource_file])
    original_name = models.CharField(max_length=255, blank=True)
    url = models.URLField("lien", blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return self.title

    @property
    def extension(self):
        return os.path.splitext(self.original_name or self.file.name)[1].lower()
