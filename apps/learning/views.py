from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.communication.services import notify
from apps.core.permissions import role_required
from apps.courses.access import can_view_content, is_enrolled
from apps.courses.models import Course, Lesson
from django.contrib.auth.decorators import login_required

from .models import LessonProgress
from .services import log_activity, student_progress


@role_required("student")
def my_courses(request):
    courses = list(Course.objects.filter(enrollments__student=request.user).select_related("teacher", "category").distinct())
    progress = student_progress(request.user, courses)
    items = [{"course": c, **progress.get(c.id, {"done": 0, "total": 0, "pct": 0})} for c in courses]
    return render(request, "learning/my_courses.html", {"items": items})


@login_required
def lesson_view(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("chapter__course__teacher"), pk=pk)
    course = lesson.chapter.course
    if not can_view_content(request.user, course):
        raise PermissionDenied
    enrolled = is_enrolled(request.user, course)
    completed_ids = set()
    if enrolled:
        LessonProgress.objects.get_or_create(student=request.user, lesson=lesson)
        completed_ids = set(LessonProgress.objects.filter(student=request.user, lesson__chapter__course=course, is_completed=True).values_list("lesson_id", flat=True))
    chapters = course.chapters.prefetch_related("lessons")
    flat = [ls for ch in chapters for ls in ch.lessons.all()]
    idx = next(i for i, ls in enumerate(flat) if ls.id == lesson.id)
    return render(request, "learning/lesson.html", {
        "lesson": lesson, "course": course, "chapters": chapters, "enrolled": enrolled,
        "completed_ids": completed_ids, "is_done": lesson.id in completed_ids,
        "prev_lesson": flat[idx - 1] if idx > 0 else None,
        "next_lesson": flat[idx + 1] if idx < len(flat) - 1 else None,
        "resources": lesson.resources.all(),
    })


@role_required("student")
@require_POST
def lesson_complete(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("chapter__course"), pk=pk)
    course = lesson.chapter.course
    if not is_enrolled(request.user, course):
        raise PermissionDenied
    progress, _ = LessonProgress.objects.get_or_create(student=request.user, lesson=lesson)
    if request.POST.get("action") == "undo":
        progress.is_completed, progress.completed_at = False, None
        progress.save(update_fields=["is_completed", "completed_at"])
        messages.info(request, "Leçon marquée comme non terminée.")
    elif not progress.is_completed:
        progress.is_completed, progress.completed_at = True, timezone.now()
        progress.save(update_fields=["is_completed", "completed_at"])
        log_activity(request.user, "lesson", f"Leçon terminée : {lesson.title}", course)
        info = student_progress(request.user, [course]).get(course.id)
        if info and info["pct"] == 100:
            notify([request.user], "course", f"Félicitations, vous avez terminé « {course.title} » !", f"/courses/{course.pk}/")
            messages.success(request, "Bravo, vous avez terminé tout le cours !")
        else:
            messages.success(request, "Leçon terminée.")
    return redirect("learning:lesson", pk=pk)
