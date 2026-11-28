from django.db import transaction
from django.utils import timezone

from apps.courses.access import is_owner, is_supervisor

from .models import AttemptAnswer, Question, Quiz, QuizAttempt


@transaction.atomic
def grade_quiz(quiz, student, post):
    """Corrige automatiquement un quiz à partir des données envoyées (le navigateur ne connaît jamais les bonnes réponses)."""
    questions = list(quiz.questions.prefetch_related("choices"))
    attempt = QuizAttempt.objects.create(quiz=quiz, student=student, max_score=sum(q.points for q in questions))
    total = 0
    for q in questions:
        key = f"q{q.id}"
        answer = AttemptAnswer(attempt=attempt, question=q)
        chosen_ids = set()
        if q.qtype == Question.Type.TEXT:
            answer.text_answer = post.get(key, "").strip()[:500]
            ok = bool(answer.text_answer) and answer.text_answer.casefold() in q.accepted_answers()
        else:
            valid = {c.id: c for c in q.choices.all()}
            chosen_ids = {int(x) for x in post.getlist(key) if x.isdigit() and int(x) in valid}
            if q.qtype == Question.Type.SINGLE and len(chosen_ids) > 1:
                chosen_ids = set()
            correct_ids = {c.id for c in valid.values() if c.is_correct}
            ok = bool(chosen_ids) and chosen_ids == correct_ids
        answer.points_awarded = q.points if ok else 0
        total += answer.points_awarded
        answer.save()
        if chosen_ids:
            answer.selected_choices.set(chosen_ids)
    attempt.score = total
    attempt.submitted_at = timezone.now()
    attempt.save(update_fields=["score", "submitted_at"])
    return attempt


def answers_visible(user, attempt):
    """Les étudiants ne voient les bonnes réponses que selon la règle choisie par l'enseignant."""
    course = attempt.quiz.course
    if is_owner(user, course) or is_supervisor(user):
        return True
    policy = attempt.quiz.answers_policy
    if policy == Quiz.AnswersPolicy.AFTER_SUBMIT:
        return True
    if policy == Quiz.AnswersPolicy.AFTER_DUE:
        return attempt.quiz.is_closed
    return False
