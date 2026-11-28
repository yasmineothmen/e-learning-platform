from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from apps.core.utils import secure_path
from apps.core.validators import validate_resource_file, validate_submission_file
from apps.courses.models import Course


def assignment_file_path(instance, filename):
    return secure_path(f"assignments/{instance.course_id}", filename)


def submission_file_path(instance, filename):
    return secure_path(f"submissions/{instance.assignment_id}", filename)


class Quiz(models.Model):
    class AnswersPolicy(models.TextChoices):
        NEVER = "never", "Ne jamais montrer les bonnes réponses"
        AFTER_SUBMIT = "after_submit", "Après chaque soumission"
        AFTER_DUE = "after_due", "Après la date limite"

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="quizzes")
    title = models.CharField("titre", max_length=150)
    description = models.TextField("consignes", blank=True)
    max_attempts = models.PositiveSmallIntegerField("tentatives autorisées", default=1, validators=[MinValueValidator(1), MaxValueValidator(20)])
    due_date = models.DateTimeField("date limite", null=True, blank=True)
    passing_score = models.PositiveSmallIntegerField("seuil de réussite (%)", default=50, validators=[MaxValueValidator(100)])
    answers_policy = models.CharField("bonnes réponses", max_length=20, choices=AnswersPolicy.choices, default=AnswersPolicy.AFTER_DUE)
    is_published = models.BooleanField("publié (visible par les étudiants)", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "quizzes"

    def __str__(self):
        return self.title

    @property
    def total_points(self):
        return self.questions.aggregate(t=Sum("points"))["t"] or 0

    @property
    def is_closed(self):
        return bool(self.due_date and timezone.now() > self.due_date)


class Question(models.Model):
    class Type(models.TextChoices):
        SINGLE = "single", "Choix unique"
        MULTIPLE = "multiple", "Choix multiples"
        TEXT = "text", "Réponse textuelle"

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.TextField("énoncé")
    qtype = models.CharField("type", max_length=10, choices=Type.choices, default=Type.SINGLE)
    points = models.PositiveSmallIntegerField("points", default=1, validators=[MinValueValidator(1)])
    expected_answer = models.CharField("réponse(s) attendue(s)", max_length=250, blank=True, help_text="Réponse textuelle uniquement. Séparez plusieurs réponses acceptées par « | ». La casse est ignorée.")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text[:60]

    def accepted_answers(self):
        return [a.strip().casefold() for a in self.expected_answer.split("|") if a.strip()]


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices")
    text = models.CharField("proposition", max_length=250)
    is_correct = models.BooleanField("correcte", default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text


class QuizAttempt(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quiz_attempts")
    submitted_at = models.DateTimeField(default=timezone.now)
    score = models.PositiveIntegerField(default=0)
    max_score = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-submitted_at"]

    @property
    def percent(self):
        return round(self.score * 100 / self.max_score) if self.max_score else 0

    @property
    def passed(self):
        return self.percent >= self.quiz.passing_score


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="given_answers")
    selected_choices = models.ManyToManyField(Choice, blank=True)
    text_answer = models.CharField(max_length=500, blank=True)
    points_awarded = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "question"], name="unique_answer_per_question")]


class Assignment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="assignments")
    title = models.CharField("titre", max_length=150)
    instructions = models.TextField("consignes")
    due_date = models.DateTimeField("date limite", null=True, blank=True)
    max_grade = models.PositiveSmallIntegerField("note maximale", default=20, validators=[MinValueValidator(1)])
    allow_late = models.BooleanField("accepter les rendus en retard", default=True)
    attachment = models.FileField("document joint", upload_to=assignment_file_path, blank=True, validators=[validate_resource_file])
    attachment_name = models.CharField(max_length=255, blank=True)
    is_published = models.BooleanField("publié (visible par les étudiants)", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_closed(self):
        return bool(self.due_date and timezone.now() > self.due_date and not self.allow_late)


class Submission(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="submissions")
    file = models.FileField("fichier", upload_to=submission_file_path, blank=True, validators=[validate_submission_file])
    original_name = models.CharField(max_length=255, blank=True)
    text = models.TextField("commentaire / réponse", blank=True)
    submitted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [models.UniqueConstraint(fields=["assignment", "student"], name="unique_submission")]

    @property
    def is_late(self):
        d = self.assignment.due_date
        return bool(d and self.submitted_at > d)


class Grade(models.Model):
    submission = models.OneToOneField(Submission, on_delete=models.CASCADE, related_name="grade")
    value = models.DecimalField("note", max_digits=5, decimal_places=2)
    feedback = models.TextField("commentaire de correction", blank=True)
    is_published = models.BooleanField("publier la note à l'étudiant", default=False)
    graded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="given_grades")
    graded_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)
