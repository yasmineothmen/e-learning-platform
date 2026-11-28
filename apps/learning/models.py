from django.conf import settings
from django.db import models

from apps.courses.models import Course, Lesson


class LessonProgress(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lesson_progress")
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress")
    first_viewed_at = models.DateTimeField(auto_now_add=True)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "lesson"], name="unique_lesson_progress")]

    def __str__(self):
        return f"{self.student} - {self.lesson}"


class Activity(models.Model):
    """Journal d'activité : alimente les « activités récentes » des tableaux de bord."""

    class Kind(models.TextChoices):
        ENROLL = "enroll", "Inscription"
        LESSON = "lesson", "Leçon terminée"
        QUIZ = "quiz", "Quiz"
        SUBMISSION = "submission", "Devoir rendu"
        GRADE = "grade", "Note publiée"
        FORUM = "forum", "Forum"
        COURSE = "course", "Cours"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="activities")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True, related_name="activities")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    text = models.CharField(max_length=250)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "activities"

    def __str__(self):
        return self.text
