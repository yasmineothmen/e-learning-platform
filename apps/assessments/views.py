from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Max  # noqa: F401
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.communication.services import notify
from apps.core.permissions import role_required
from apps.core.utils import serve_private
from apps.courses.access import can_view_content, is_enrolled, is_owner, is_supervisor
from apps.courses.models import Course
from apps.learning.services import log_activity

from .forms import AssignmentForm, ChoiceFormSet, GradeForm, QuestionForm, QuizForm, SubmissionForm
from .models import Assignment, Grade, Question, Quiz, QuizAttempt, Submission
from .services import answers_visible, grade_quiz


def _enrolled_students(course):
    return [e.student for e in course.enrollments.select_related("student").filter(student__is_active=True)]


def _owned_course(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    if not is_owner(request.user, course):
        raise PermissionDenied
    return course


def _owned_quiz(request, pk):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), pk=pk)
    if not is_owner(request.user, quiz.course):
        raise PermissionDenied
    return quiz


def _owned_assignment(request, pk):
    a = get_object_or_404(Assignment.objects.select_related("course"), pk=pk)
    if not is_owner(request.user, a.course):
        raise PermissionDenied
    return a


# ======================= QUIZ : enseignant =======================

@role_required("teacher")
def quiz_create(request, course_id):
    course = _owned_course(request, course_id)
    form = QuizForm(request.POST or None, initial={"max_attempts": 1, "passing_score": 50})
    if request.method == "POST" and form.is_valid():
        quiz = form.save(commit=False)
        quiz.course = course
        quiz.save()
        if quiz.is_published:
            notify(_enrolled_students(course), "quiz", f"Nouveau quiz : {quiz.title} ({course.title})", f"/quizzes/{quiz.pk}/")
        messages.success(request, "Quiz créé. Ajoutez maintenant des questions.")
        return redirect("assessments:quiz_detail", pk=quiz.pk)
    return render(request, "assessments/quiz_form.html", {"form": form, "title": "Nouveau quiz", "course": course})


@role_required("teacher")
def quiz_edit(request, pk):
    quiz = _owned_quiz(request, pk)
    was_published = quiz.is_published
    form = QuizForm(request.POST or None, instance=quiz)
    if request.method == "POST" and form.is_valid():
        quiz = form.save()
        if quiz.is_published and not was_published:
            notify(_enrolled_students(quiz.course), "quiz", f"Nouveau quiz : {quiz.title} ({quiz.course.title})", f"/quizzes/{quiz.pk}/")
        messages.success(request, "Quiz mis à jour.")
        return redirect("assessments:quiz_detail", pk=quiz.pk)
    return render(request, "assessments/quiz_form.html", {"form": form, "title": "Modifier le quiz", "course": quiz.course})


@role_required("teacher")
@require_POST
def quiz_delete(request, pk):
    quiz = _owned_quiz(request, pk)
    course_id = quiz.course_id
    quiz.delete()
    messages.success(request, "Quiz supprimé.")
    return redirect("courses:detail", pk=course_id)


@role_required("teacher")
def question_edit(request, quiz_id=None, pk=None):
    if pk:
        question = get_object_or_404(Question.objects.select_related("quiz__course"), pk=pk)
        quiz = question.quiz
    else:
        question, quiz = None, get_object_or_404(Quiz.objects.select_related("course"), pk=quiz_id)
    if not is_owner(request.user, quiz.course):
        raise PermissionDenied
    form = QuestionForm(request.POST or None, instance=question)
    formset = ChoiceFormSet(request.POST or None, instance=question)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        qtype = form.cleaned_data["qtype"]
        choices = [f.cleaned_data for f in formset.forms if f.cleaned_data and not f.cleaned_data.get("DELETE") and f.cleaned_data.get("text")]
        error = None
        if qtype == Question.Type.TEXT:
            if not form.cleaned_data["expected_answer"].strip():
                error = "Indiquez la réponse attendue pour une question textuelle."
        else:
            correct = sum(1 for c in choices if c.get("is_correct"))
            if len(choices) < 2:
                error = "Ajoutez au moins deux propositions."
            elif qtype == Question.Type.SINGLE and correct != 1:
                error = "Une question à choix unique doit avoir exactement une bonne réponse."
            elif qtype == Question.Type.MULTIPLE and correct < 1:
                error = "Cochez au moins une bonne réponse."
        if error:
            form.add_error(None, error)
        else:
            obj = form.save(commit=False)
            obj.quiz = quiz
            if not obj.pk:
                obj.order = quiz.questions.count() + 1
            if qtype != Question.Type.TEXT:
                obj.expected_answer = ""
            obj.save()
            if qtype == Question.Type.TEXT:
                obj.choices.all().delete()
            else:
                formset.instance = obj
                formset.save()
            messages.success(request, "Question enregistrée.")
            return redirect("assessments:quiz_detail", pk=quiz.pk)
    return render(request, "assessments/question_form.html", {"form": form, "formset": formset, "quiz": quiz, "question": question})


@role_required("teacher")
@require_POST
def question_delete(request, pk):
    question = get_object_or_404(Question.objects.select_related("quiz__course"), pk=pk)
    if not is_owner(request.user, question.quiz.course):
        raise PermissionDenied
    quiz_id = question.quiz_id
    question.delete()
    messages.success(request, "Question supprimée.")
    return redirect("assessments:quiz_detail", pk=quiz_id)


@login_required
def quiz_detail(request, pk):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), pk=pk)
    course, user = quiz.course, request.user
    manager = is_owner(user, course) or is_supervisor(user)
    if not can_view_content(user, course) or (not manager and not quiz.is_published):
        raise PermissionDenied
    ctx = {"quiz": quiz, "course": course, "manager": manager, "owner": is_owner(user, course)}
    if manager:
        ctx["questions"] = quiz.questions.prefetch_related("choices")
    else:
        attempts = list(quiz.attempts.filter(student=user))
        used = len(attempts)
        ctx.update({
            "attempts": attempts, "used": used, "question_count": quiz.questions.count(),
            "can_take": used < quiz.max_attempts and not quiz.is_closed and quiz.questions.exists(),
            "show_best": bool(attempts),
        })
    return render(request, "assessments/quiz_detail.html", ctx)


@role_required("student")
def quiz_take(request, pk):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), pk=pk, is_published=True)
    if not is_enrolled(request.user, quiz.course):
        raise PermissionDenied
    used = quiz.attempts.filter(student=request.user).count()
    problem = None
    if quiz.is_closed:
        problem = "La date limite de ce quiz est dépassée."
    elif used >= quiz.max_attempts:
        problem = "Vous avez utilisé toutes vos tentatives."
    elif not quiz.questions.exists():
        problem = "Ce quiz ne contient pas encore de questions."
    if problem:
        messages.error(request, problem)
        return redirect("assessments:quiz_detail", pk=quiz.pk)
    if request.method == "POST":
        attempt = grade_quiz(quiz, request.user, request.POST)
        log_activity(request.user, "quiz", f"Quiz « {quiz.title} » : {attempt.score}/{attempt.max_score}", quiz.course)
        messages.success(request, "Quiz envoyé et corrigé.")
        return redirect("assessments:attempt_result", pk=attempt.pk)
    questions = quiz.questions.prefetch_related("choices")
    return render(request, "assessments/quiz_take.html", {"quiz": quiz, "questions": questions, "used": used})


@login_required
def attempt_result(request, pk):
    attempt = get_object_or_404(QuizAttempt.objects.select_related("quiz__course", "student"), pk=pk)
    quiz, user = attempt.quiz, request.user
    manager = is_owner(user, quiz.course) or is_supervisor(user)
    if not manager and attempt.student_id != user.id:
        raise PermissionDenied
    show = answers_visible(user, attempt)
    details = []
    if show:
        by_q = {a.question_id: a for a in attempt.answers.prefetch_related("selected_choices")}
        for q in quiz.questions.prefetch_related("choices"):
            ans = by_q.get(q.id)
            details.append({
                "question": q, "answer": ans,
                "selected": {c.id for c in ans.selected_choices.all()} if ans else set(),
                "ok": bool(ans and ans.points_awarded == q.points),
            })
    return render(request, "assessments/attempt_result.html", {"attempt": attempt, "quiz": quiz, "show": show, "details": details, "manager": manager})


@login_required
def quiz_results(request, pk):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), pk=pk)
    if not (is_owner(request.user, quiz.course) or is_supervisor(request.user)):
        raise PermissionDenied
    attempts = quiz.attempts.select_related("student")
    best = {}
    for a in attempts:
        if a.student_id not in best or a.percent > best[a.student_id].percent:
            best[a.student_id] = a
    avg = round(sum(a.percent for a in best.values()) / len(best)) if best else None
    return render(request, "assessments/quiz_results.html", {"quiz": quiz, "attempts": attempts, "participants": len(best), "avg": avg})


# ======================= DEVOIRS =======================

@role_required("teacher")
def assignment_create(request, course_id):
    course = _owned_course(request, course_id)
    form = AssignmentForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.course = course
        up = form.cleaned_data.get("attachment")
        a.attachment_name = up.name[:255] if up else ""
        a.save()
        if a.is_published:
            notify(_enrolled_students(course), "assignment", f"Nouveau devoir : {a.title} ({course.title})", f"/assignments/{a.pk}/")
        messages.success(request, "Devoir créé.")
        return redirect("assessments:assignment_detail", pk=a.pk)
    return render(request, "assessments/assignment_form.html", {"form": form, "title": "Nouveau devoir", "course": course})


@role_required("teacher")
def assignment_edit(request, pk):
    a = _owned_assignment(request, pk)
    was_published = a.is_published
    form = AssignmentForm(request.POST or None, request.FILES or None, instance=a)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        up = request.FILES.get("attachment")
        if up:
            a.attachment_name = up.name[:255]
        a.save()
        if a.is_published and not was_published:
            notify(_enrolled_students(a.course), "assignment", f"Nouveau devoir : {a.title} ({a.course.title})", f"/assignments/{a.pk}/")
        messages.success(request, "Devoir mis à jour.")
        return redirect("assessments:assignment_detail", pk=a.pk)
    return render(request, "assessments/assignment_form.html", {"form": form, "title": "Modifier le devoir", "course": a.course})


@role_required("teacher")
@require_POST
def assignment_delete(request, pk):
    a = _owned_assignment(request, pk)
    course_id = a.course_id
    a.delete()
    messages.success(request, "Devoir supprimé.")
    return redirect("courses:detail", pk=course_id)


@login_required
def assignment_detail(request, pk):
    a = get_object_or_404(Assignment.objects.select_related("course"), pk=pk)
    course, user = a.course, request.user
    owner, supervisor = is_owner(user, course), is_supervisor(user)
    if not can_view_content(user, course) or (not (owner or supervisor) and not a.is_published):
        raise PermissionDenied
    ctx = {"a": a, "course": course, "owner": owner, "supervisor": supervisor}
    if owner or supervisor:
        subs = list(a.submissions.select_related("student", "grade"))
        submitted = {s.student_id for s in subs}
        ctx.update({
            "submissions": subs,
            "missing": [s for s in _enrolled_students(course) if s.id not in submitted],
            "pending": sum(1 for s in subs if not hasattr(s, "grade")),
            "unpublished": Grade.objects.filter(submission__assignment=a, is_published=False).count(),
        })
        return render(request, "assessments/assignment_detail.html", ctx)
    # étudiant
    sub = a.submissions.filter(student=user).first()
    grade = getattr(sub, "grade", None) if sub else None
    locked = grade is not None
    form = None
    if not locked and not a.is_closed:
        form = SubmissionForm(request.POST or None, request.FILES or None, instance=sub)
        if request.method == "POST" and form.is_valid():
            s = form.save(commit=False)
            s.assignment, s.student, s.submitted_at = a, user, timezone.now()
            up = request.FILES.get("file")
            if up:
                s.original_name = up.name[:255]
            s.save()
            log_activity(user, "submission", f"Devoir rendu : {a.title}", course)
            notify([course.teacher], "assignment", f"{user.display_name} a rendu « {a.title} ».", f"/assignments/{a.pk}/")
            messages.success(request, "Votre devoir a bien été envoyé.")
            return redirect("assessments:assignment_detail", pk=a.pk)
    ctx.update({"sub": sub, "grade": grade if (grade and grade.is_published) else None, "graded_unpublished": bool(grade and not grade.is_published), "locked": locked, "form": form})
    return render(request, "assessments/assignment_student.html", ctx)


@login_required
def assignment_file(request, pk):
    a = get_object_or_404(Assignment.objects.select_related("course"), pk=pk)
    if not can_view_content(request.user, a.course):
        raise PermissionDenied
    return serve_private(a.attachment, a.attachment_name)


@login_required
def submission_download(request, pk):
    s = get_object_or_404(Submission.objects.select_related("assignment__course"), pk=pk)
    course = s.assignment.course
    if not (s.student_id == request.user.id or is_owner(request.user, course) or is_supervisor(request.user)):
        raise PermissionDenied
    return serve_private(s.file, s.original_name)


@role_required("teacher")
def submission_grade(request, pk):
    s = get_object_or_404(Submission.objects.select_related("assignment__course", "student"), pk=pk)
    a = s.assignment
    if not is_owner(request.user, a.course):
        raise PermissionDenied
    grade = getattr(s, "grade", None)
    was_published = bool(grade and grade.is_published)
    form = GradeForm(request.POST or None, instance=grade, assignment=a)
    if request.method == "POST" and form.is_valid():
        g = form.save(commit=False)
        g.submission, g.graded_by = s, request.user
        if g.is_published and not was_published:
            g.published_at = timezone.now()
        g.save()
        if g.is_published and not was_published:
            notify([s.student], "grade", f"Note publiée pour « {a.title} » : {g.value}/{a.max_grade}", "/my-grades/")
            log_activity(s.student, "grade", f"Note reçue pour « {a.title} »", a.course)
        messages.success(request, "Correction enregistrée.")
        return redirect("assessments:assignment_detail", pk=a.pk)
    return render(request, "assessments/grade_form.html", {"form": form, "s": s, "a": a})


@role_required("teacher")
@require_POST
def publish_grades(request, pk):
    a = _owned_assignment(request, pk)
    pending = list(Grade.objects.filter(submission__assignment=a, is_published=False).select_related("submission__student"))
    for g in pending:
        g.is_published, g.published_at = True, timezone.now()
        g.save(update_fields=["is_published", "published_at"])
    notify([g.submission.student for g in pending], "grade", f"Votre note pour « {a.title} » est disponible.", "/my-grades/")
    messages.success(request, f"{len(pending)} note(s) publiée(s)." if pending else "Aucune note en attente de publication.")
    return redirect("assessments:assignment_detail", pk=a.pk)


@role_required("teacher")
def grading_queue(request):
    subs = Submission.objects.filter(assignment__course__teacher=request.user, grade__isnull=True).select_related("student", "assignment__course").order_by("submitted_at")
    return render(request, "assessments/grading_queue.html", {"subs": subs})


@role_required("student")
def my_grades(request):
    grades = Grade.objects.filter(submission__student=request.user, is_published=True).select_related("submission__assignment__course").order_by("-published_at")
    attempts = QuizAttempt.objects.filter(student=request.user).select_related("quiz__course").order_by("-submitted_at")
    return render(request, "assessments/my_grades.html", {"grades": grades, "attempts": attempts})
