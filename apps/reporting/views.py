import csv

from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from apps.assessments.models import Assignment, Grade, Quiz
from apps.core.permissions import role_required
from apps.courses.access import is_owner, is_supervisor
from apps.courses.models import Course
from apps.learning.services import course_summaries, progress_rows, student_summaries

from .services import assignment_percent_by_course, distribution, quiz_percent_by_course

LOW_PROGRESS = 30


def _csv_response(filename):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # BOM : ouverture correcte dans Excel
    return response


def _visible_courses(user):
    if is_supervisor(user):
        return Course.objects.all()
    return Course.objects.filter(teacher=user)


def _course_or_403(user, pk):
    course = get_object_or_404(Course.objects.select_related("teacher"), pk=pk)
    if not (is_owner(user, course) or is_supervisor(user)):
        raise PermissionDenied
    return course


@role_required("admin", "coordinator", "teacher")
def index(request):
    courses = list(_visible_courses(request.user).select_related("teacher"))
    rows = progress_rows(courses=courses)
    summary = course_summaries(rows)
    ids = [c.id for c in courses]
    quiz_avg, assign_avg = quiz_percent_by_course(ids), assignment_percent_by_course(ids)
    items = []
    for c in courses:
        s = summary.get(c.id, {"students": 0, "avg": 0, "completed": 0})
        items.append({"course": c, **s, "completion": round(s["completed"] * 100 / s["students"]) if s["students"] else 0,
                      "quiz": quiz_avg.get(c.id), "assign": assign_avg.get(c.id)})
    return render(request, "reporting/index.html", {"items": items})


@role_required("admin", "coordinator", "teacher")
def course_report(request, pk):
    course = _course_or_403(request.user, pk)
    rows = sorted(progress_rows(courses=[course]), key=lambda r: r["student"].display_name)
    quizzes = []
    for q in Quiz.objects.filter(course=course):
        attempts = list(q.attempts.all())
        pcts = [a.percent for a in attempts]
        quizzes.append({"quiz": q, "attempts": len(attempts), "students": len({a.student_id for a in attempts}),
                        "avg": round(sum(pcts) / len(pcts)) if pcts else None,
                        "passed": sum(1 for a in attempts if a.passed)})
    assignments = []
    for a in Assignment.objects.filter(course=course):
        grades = list(Grade.objects.filter(submission__assignment=a))
        vals = [float(g.value) * 100 / a.max_grade for g in grades]
        assignments.append({"assignment": a, "submitted": a.submissions.count(), "graded": len(grades),
                            "avg": round(sum(vals) / len(vals)) if vals else None})
    n = len(rows)
    completed = sum(1 for r in rows if r["total"] and r["pct"] == 100)
    ctx = {
        "course": course, "rows": rows, "quizzes": quizzes, "assignments": assignments, "students": n,
        "avg": round(sum(r["pct"] for r in rows) / n) if n else 0,
        "completion": round(completed * 100 / n) if n else 0,
        "lesson_total": rows[0]["total"] if rows else course.chapters.aggregate(n=Count("lessons"))["n"],
        "chart": {"type": "bar", "labels": distribution(rows)["labels"], "series": [{"label": "Étudiants", "data": distribution(rows)["data"]}]},
    }
    return render(request, "reporting/course.html", ctx)


@role_required("admin", "coordinator", "teacher")
def export_course(request, pk):
    course = _course_or_403(request.user, pk)
    response = _csv_response(f"rapport-cours-{course.pk}.csv")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Étudiant", "Identifiant", "E-mail", "Leçons terminées", "Total leçons", "Progression (%)", "Inscrit le"])
    for r in sorted(progress_rows(courses=[course]), key=lambda r: r["student"].display_name):
        s = r["student"]
        writer.writerow([s.display_name, s.username, s.email, r["done"], r["total"], r["pct"], r["enrollment"].enrolled_at.strftime("%d/%m/%Y")])
    return response


@role_required("admin", "coordinator")
def students_report(request):
    try:
        threshold = int(request.GET.get("threshold", LOW_PROGRESS))
    except ValueError:
        threshold = LOW_PROGRESS
    summaries = student_summaries(progress_rows())
    only_low = request.GET.get("low") == "1"
    if only_low:
        summaries = [s for s in summaries if s["avg"] < threshold]
    return render(request, "reporting/students.html", {"summaries": summaries, "threshold": threshold, "only_low": only_low})


@role_required("admin", "coordinator")
def export_students(request):
    response = _csv_response("rapport-etudiants.csv")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Étudiant", "Identifiant", "E-mail", "Cours suivis", "Leçons terminées", "Total leçons", "Progression moyenne (%)"])
    for s in student_summaries(progress_rows()):
        u = s["student"]
        writer.writerow([u.display_name, u.username, u.email, s["courses"], s["done"], s["total"], s["avg"]])
    return response
