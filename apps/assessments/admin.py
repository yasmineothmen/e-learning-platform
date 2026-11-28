from django.contrib import admin

from .models import Assignment, AttemptAnswer, Choice, Grade, Question, Quiz, QuizAttempt, Submission

for m in (Quiz, Question, Choice, QuizAttempt, AttemptAnswer, Assignment, Submission, Grade):
    admin.site.register(m)
