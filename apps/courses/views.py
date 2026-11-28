from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.communication.services import notify
from apps.core.models import PlatformSettings
from apps.core.permissions import role_required
from apps.core.utils import paginate, serve_private
from apps.learning.models import LessonProgress
from apps.learning.services import log_activity, progress_rows, student_progress

from .access import can_view_content, can_view_course, is_enrolled, is_owner, is_supervisor
from .forms import AddStudentForm, CategoryForm, ChapterForm, CourseForm, LessonForm, ResourceForm
from .models import Category, Chapter, Course, Enrollment, Lesson, Resource


def _owned_course(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if not is_owner(request.user, course):
        raise PermissionDenied
    return course


def _move(obj, siblings_qs, direction):
    siblings = list(siblings_qs.order_by("order", "id"))
    i = siblings.index(obj)
    j = i - 1 if direction == "up" else i + 1
    if 0 <= j < len(siblings):
        siblings[i], siblings[j] = siblings[j], siblings[i]
    for pos, item in enumerate(siblings, 1):
        if item.order != pos:
            item.order = pos
            item.save(update_fields=["order"])


def _announce_course(course):
    students = User.objects.filter(role=User.Role.STUDENT, is_active=True)
    notify(students, "course", f"Nouveau cours disponible : {course.title}", f"/courses/{course.pk}/")


# ---------- Catalogue et fiche cours ----------

@login_required
def catalog(request):
    qs = Course.objects.select_related("teacher", "category").annotate(student_count=Count("enrollments", distinct=True)).order_by("-created_at")
    if not is_supervisor(request.user):
        qs = qs.filter(status=Course.Status.PUBLISHED)
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "")
    level = request.GET.get("level", "")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(teacher__last_name__icontains=q))
    if cat.isdigit():
        qs = qs.filter(category_id=int(cat))
    if level in Course.Level.values:
        qs = qs.filter(level=level)
    enrolled = set()
    if request.user.role == User.Role.STUDENT:
        enrolled = set(Enrollment.objects.filter(student=request.user).values_list("course_id", flat=True))
    return render(request, "courses/catalog.html", {
        "page": paginate(request, qs, 9), "categories": Category.objects.all(), "levels": Course.Level.choices,
        "q": q, "cat": cat, "level": level, "enrolled": enrolled,
    })


@role_required("teacher")
def my_teaching(request):
    courses = list(Course.objects.filter(teacher=request.user).select_related("category")
                   .annotate(student_count=Count("enrollments", distinct=True), lesson_total=Count("chapters__lessons", distinct=True)))
    return render(request, "courses/mine.html", {"courses": courses})


@login_required
def course_detail(request, pk):
    course = get_object_or_404(Course.objects.select_related("teacher", "category"), pk=pk)
    user = request.user
    if not can_view_course(user, course):
        raise Http404
    owner, supervisor = is_owner(user, course), is_supervisor(user)
    enrolled = is_enrolled(user, course)
    full_access = can_view_content(user, course)
    chapters = course.chapters.prefetch_related("lessons")
    completed_ids, progress, next_lesson = set(), None, None
    if enrolled:
        completed_ids = set(LessonProgress.objects.filter(student=user, lesson__chapter__course=course, is_completed=True).values_list("lesson_id", flat=True))
        progress = student_progress(user, [course]).get(course.id)
        for ch in chapters:
            for ls in ch.lessons.all():
                if ls.id not in completed_ids and next_lesson is None:
                    next_lesson = ls
    quizzes = assignments = []
    if full_access:
        quizzes = course.quizzes.all() if (owner or supervisor) else course.quizzes.filter(is_published=True)
        assignments = course.assignments.all() if (owner or supervisor) else course.assignments.filter(is_published=True)
    lesson_total = Lesson.objects.filter(chapter__course=course).count()
    return render(request, "courses/detail.html", {
        "course": course, "chapters": chapters, "owner": owner, "supervisor": supervisor, "enrolled": enrolled,
        "full_access": full_access, "completed_ids": completed_ids, "progress": progress, "next_lesson": next_lesson,
        "quizzes": quizzes, "assignments": assignments, "lesson_total": lesson_total,
        "student_count": course.enrollments.count(),
        "can_enroll": user.role == User.Role.STUDENT and course.is_published and not enrolled and PlatformSettings.load().allow_self_enrollment,
    })


# ---------- Création / édition des cours (enseignant) ----------

@role_required("teacher")
def course_create(request):
    form = CourseForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        course = form.save(commit=False)
        course.teacher = request.user
        course.save()
        log_activity(request.user, "course", f"Cours créé : {course.title}", course)
        if course.is_published:
            _announce_course(course)
        messages.success(request, "Cours créé. Ajoutez maintenant des chapitres et des leçons.")
        return redirect("courses:manage", pk=course.pk)
    return render(request, "courses/course_form.html", {"form": form, "title": "Nouveau cours"})


@role_required("teacher")
def course_edit(request, pk):
    course = _owned_course(request, pk)
    was_published = course.is_published
    form = CourseForm(request.POST or None, request.FILES or None, instance=course)
    if request.method == "POST" and form.is_valid():
        course = form.save()
        if course.is_published and not was_published:
            _announce_course(course)
        messages.success(request, "Cours mis à jour.")
        return redirect("courses:manage", pk=course.pk)
    return render(request, "courses/course_form.html", {"form": form, "title": "Modifier le cours", "course": course})


@role_required("teacher")
@require_POST
def course_delete(request, pk):
    course = _owned_course(request, pk)
    course.delete()
    messages.success(request, "Cours supprimé.")
    return redirect("courses:mine")


@role_required("teacher")
def course_manage(request, pk):
    course = _owned_course(request, pk)
    chapters = course.chapters.prefetch_related("lessons__resources")
    return render(request, "courses/manage.html", {"course": course, "chapters": chapters, "chapter_form": ChapterForm()})


@role_required("teacher")
@require_POST
def chapter_create(request, pk):
    course = _owned_course(request, pk)
    form = ChapterForm(request.POST)
    if form.is_valid():
        ch = form.save(commit=False)
        ch.course = course
        ch.order = (course.chapters.aggregate(m=Max("order"))["m"] or 0) + 1
        ch.save()
        messages.success(request, "Chapitre ajouté.")
    else:
        messages.error(request, "Le titre du chapitre est obligatoire.")
    return redirect("courses:manage", pk=course.pk)


@role_required("teacher")
def chapter_edit(request, pk):
    chapter = get_object_or_404(Chapter.objects.select_related("course"), pk=pk)
    if not is_owner(request.user, chapter.course):
        raise PermissionDenied
    form = ChapterForm(request.POST or None, instance=chapter)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Chapitre mis à jour.")
        return redirect("courses:manage", pk=chapter.course_id)
    return render(request, "courses/simple_form.html", {"form": form, "title": "Modifier le chapitre", "back": chapter.course})


@role_required("teacher")
@require_POST
def chapter_delete(request, pk):
    chapter = get_object_or_404(Chapter.objects.select_related("course"), pk=pk)
    if not is_owner(request.user, chapter.course):
        raise PermissionDenied
    chapter.delete()
    messages.success(request, "Chapitre supprimé.")
    return redirect("courses:manage", pk=chapter.course_id)


@role_required("teacher")
@require_POST
def chapter_move(request, pk, direction):
    chapter = get_object_or_404(Chapter.objects.select_related("course"), pk=pk)
    if not is_owner(request.user, chapter.course) or direction not in ("up", "down"):
        raise PermissionDenied
    _move(chapter, chapter.course.chapters.all(), direction)
    return redirect("courses:manage", pk=chapter.course_id)


@role_required("teacher")
def lesson_create(request, pk):
    chapter = get_object_or_404(Chapter.objects.select_related("course"), pk=pk)
    if not is_owner(request.user, chapter.course):
        raise PermissionDenied
    form = LessonForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        lesson = form.save(commit=False)
        lesson.chapter = chapter
        lesson.order = (chapter.lessons.aggregate(m=Max("order"))["m"] or 0) + 1
        lesson.save()
        messages.success(request, "Leçon créée. Vous pouvez y ajouter des ressources.")
        return redirect("courses:lesson_edit", pk=lesson.pk)
    return render(request, "courses/lesson_form.html", {"form": form, "title": "Nouvelle leçon", "course": chapter.course, "chapter": chapter})


@role_required("teacher")
def lesson_edit(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("chapter__course"), pk=pk)
    course = lesson.chapter.course
    if not is_owner(request.user, course):
        raise PermissionDenied
    form = LessonForm(request.POST or None, instance=lesson)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Leçon enregistrée.")
        return redirect("courses:lesson_edit", pk=lesson.pk)
    return render(request, "courses/lesson_form.html", {
        "form": form, "title": "Modifier la leçon", "course": course, "chapter": lesson.chapter, "lesson": lesson,
        "resources": lesson.resources.all(), "resource_form": ResourceForm(),
    })


@role_required("teacher")
@require_POST
def lesson_delete(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("chapter__course"), pk=pk)
    if not is_owner(request.user, lesson.chapter.course):
        raise PermissionDenied
    course_id = lesson.chapter.course_id
    lesson.delete()
    messages.success(request, "Leçon supprimée.")
    return redirect("courses:manage", pk=course_id)


@role_required("teacher")
@require_POST
def lesson_move(request, pk, direction):
    lesson = get_object_or_404(Lesson.objects.select_related("chapter__course"), pk=pk)
    if not is_owner(request.user, lesson.chapter.course) or direction not in ("up", "down"):
        raise PermissionDenied
    _move(lesson, lesson.chapter.lessons.all(), direction)
    return redirect("courses:manage", pk=lesson.chapter.course_id)


@role_required("teacher")
@require_POST
def resource_add(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("chapter__course"), pk=pk)
    if not is_owner(request.user, lesson.chapter.course):
        raise PermissionDenied
    form = ResourceForm(request.POST, request.FILES)
    if form.is_valid():
        res = form.save(commit=False)
        res.lesson = lesson
        upload = form.cleaned_data.get("file")
        res.original_name = upload.name[:255] if upload else ""
        res.save()
        messages.success(request, "Ressource ajoutée.")
    else:
        for field, errs in form.errors.items():
            for err in errs:
                messages.error(request, err)
    return redirect("courses:lesson_edit", pk=lesson.pk)


@role_required("teacher")
@require_POST
def resource_delete(request, pk):
    res = get_object_or_404(Resource.objects.select_related("lesson__chapter__course"), pk=pk)
    if not is_owner(request.user, res.lesson.chapter.course):
        raise PermissionDenied
    lesson_id = res.lesson_id
    if res.file:
        res.file.delete(save=False)
    res.delete()
    messages.success(request, "Ressource supprimée.")
    return redirect("courses:lesson_edit", pk=lesson_id)


@login_required
def resource_download(request, pk):
    """Téléchargement protégé : seuls le propriétaire, les superviseurs et les inscrits y ont accès."""
    res = get_object_or_404(Resource.objects.select_related("lesson__chapter__course"), pk=pk)
    if not can_view_content(request.user, res.lesson.chapter.course):
        raise PermissionDenied
    return serve_private(res.file, res.original_name, inline=request.GET.get("inline") == "1")


# ---------- Inscriptions ----------

@role_required("student")
@require_POST
def enroll(request, pk):
    course = get_object_or_404(Course, pk=pk, status=Course.Status.PUBLISHED)
    if not PlatformSettings.load().allow_self_enrollment:
        messages.error(request, "L'inscription libre est désactivée. Contactez l'enseignant.")
        return redirect("courses:detail", pk=pk)
    _, created = Enrollment.objects.get_or_create(student=request.user, course=course)
    if created:
        log_activity(request.user, "enroll", f"Inscription au cours « {course.title} »", course)
        notify([course.teacher], "course", f"{request.user.display_name} s'est inscrit à « {course.title} ».", f"/courses/{course.pk}/students/")
        messages.success(request, "Inscription confirmée. Bon apprentissage !")
    return redirect("courses:detail", pk=pk)


@role_required("student")
@require_POST
def unenroll(request, pk):
    course = get_object_or_404(Course, pk=pk)
    Enrollment.objects.filter(student=request.user, course=course).delete()
    messages.success(request, "Vous êtes désinscrit de ce cours.")
    return redirect("courses:catalog")


@role_required("teacher")
def course_students(request, pk):
    course = _owned_course(request, pk)
    rows = progress_rows(courses=[course])
    form = AddStudentForm(request.POST or None, course=course) if request.method == "POST" else AddStudentForm(course=course)
    if request.method == "POST" and form.is_valid():
        student = form.cleaned_data["student"]
        Enrollment.objects.get_or_create(student=student, course=course)
        notify([student], "course", f"Vous avez été inscrit au cours « {course.title} ».", f"/courses/{course.pk}/")
        messages.success(request, f"{student.display_name} a été inscrit.")
        return redirect("courses:students", pk=pk)
    return render(request, "courses/students.html", {"course": course, "rows": sorted(rows, key=lambda r: r["student"].display_name), "form": form})


@role_required("teacher")
@require_POST
def student_remove(request, pk, student_id):
    course = _owned_course(request, pk)
    Enrollment.objects.filter(course=course, student_id=student_id).delete()
    messages.success(request, "Étudiant retiré du cours.")
    return redirect("courses:students", pk=pk)


# ---------- Catégories (administrateur) ----------

@role_required("admin")
def category_list(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Catégorie ajoutée.")
        return redirect("courses:categories")
    cats = Category.objects.annotate(n=Count("courses"))
    return render(request, "courses/categories.html", {"form": form, "categories": cats})


@role_required("admin")
@require_POST
def category_delete(request, pk):
    get_object_or_404(Category, pk=pk).delete()
    messages.success(request, "Catégorie supprimée.")
    return redirect("courses:categories")
