from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.shortcuts import redirect, render
from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import Assignment, Grade, Quiz, QuizAttempt, Submission
from apps.core.permissions import role_required
from apps.courses.models import Course, Enrollment
from apps.learning.models import Activity
from apps.learning.services import course_summaries, progress_rows, student_progress, student_summaries
from apps.reporting.services import assignment_percent_by_course, quiz_percent_by_course
from apps.reporting.views import LOW_PROGRESS

ROLE_HOME = {"admin": "dashboard:admin", "teacher": "dashboard:teacher", "student": "dashboard:student", "coordinator": "dashboard:coordinator"}


def _chart(kind, labels, *series):
    return {"type": kind, "labels": list(labels), "series": [{"label": l, "data": list(d)} for l, d in series]}


@login_required
def home(request):
    return redirect(ROLE_HOME[request.user.role])


@role_required("admin")
def admin_dashboard(request):
    by_role = {r["role"]: r["n"] for r in User.objects.values("role").annotate(n=Count("id"))}
    by_status = {r["status"]: r["n"] for r in Course.objects.values("status").annotate(n=Count("id"))}
    since = timezone.now() - timedelta(days=183)
    monthly = list(Enrollment.objects.filter(enrolled_at__gte=since).annotate(m=TruncMonth("enrolled_at")).values("m").annotate(n=Count("id")).order_by("m"))
    ctx = {
        "stats": {
            "users": User.objects.count(), "students": by_role.get("student", 0), "teachers": by_role.get("teacher", 0),
            "coordinators": by_role.get("coordinator", 0), "courses": Course.objects.count(),
            "published": by_status.get("published", 0), "enrollments": Enrollment.objects.count(),
        },
        "roles_chart": _chart("doughnut", [dict(User.Role.choices)[r] for r in by_role], ("Utilisateurs", by_role.values())),
        "status_chart": _chart("bar", [dict(Course.Status.choices)[s] for s in by_status], ("Cours", by_status.values())),
        "monthly_chart": _chart("line", [m["m"].strftime("%m/%Y") for m in monthly], ("Inscriptions", [m["n"] for m in monthly])),
        "activities": Activity.objects.select_related("user", "course")[:10],
        "new_users": User.objects.order_by("-date_joined")[:5],
    }
    return render(request, "dashboard/admin.html", ctx)


@role_required("teacher")
def teacher_dashboard(request):
    courses = list(Course.objects.filter(teacher=request.user).select_related("category"))
    rows = progress_rows(courses=courses)
    summary = course_summaries(rows)
    items = [{"course": c, **summary.get(c.id, {"students": 0, "avg": 0, "completed": 0})} for c in courses]
    pending = Submission.objects.filter(assignment__course__teacher=request.user, grade__isnull=True).select_related("student", "assignment")
    ctx = {
        "items": items,
        "stats": {
            "courses": len(courses), "students": sum(i["students"] for i in items),
            "pending": pending.count(), "quizzes": Quiz.objects.filter(course__teacher=request.user).count(),
        },
        "pending_list": pending.order_by("submitted_at")[:6],
        "progress_chart": _chart("bar", [i["course"].title[:24] for i in items], ("Progression moyenne (%)", [i["avg"] for i in items]), ),
        "students_chart": _chart("bar", [i["course"].title[:24] for i in items], ("Étudiants inscrits", [i["students"] for i in items])),
        "activities": Activity.objects.filter(course__teacher=request.user).exclude(user=request.user).select_related("user", "course")[:8],
    }
    return render(request, "dashboard/teacher.html", ctx)


@role_required("student")
def student_dashboard(request):
    user = request.user
    courses = list(Course.objects.filter(enrollments__student=user).select_related("teacher").distinct())
    progress = student_progress(user, courses)
    items = [{"course": c, **progress.get(c.id, {"done": 0, "total": 0, "pct": 0})} for c in courses]
    done = sum(i["done"] for i in items)
    total = sum(i["total"] for i in items)
    submitted = set(Submission.objects.filter(student=user).values_list("assignment_id", flat=True))
    deadlines = [a for a in Assignment.objects.filter(course__in=courses, is_published=True, due_date__gte=timezone.now()).select_related("course").order_by("due_date") if a.id not in submitted][:5]
    ctx = {
        "items": items,
        "stats": {"courses": len(items), "done": done, "total": total, "avg": round(sum(i["pct"] for i in items) / len(items)) if items else 0},
        "deadlines": deadlines,
        "grades": Grade.objects.filter(submission__student=user, is_published=True).select_related("submission__assignment")[:4],
        "attempts": QuizAttempt.objects.filter(student=user).select_related("quiz")[:4],
        "activities": Activity.objects.filter(user=user)[:6],
        "progress_chart": _chart("bar", [i["course"].title[:24] for i in items], ("Progression (%)", [i["pct"] for i in items])),
    }
    return render(request, "dashboard/student.html", ctx)


@role_required("coordinator")
def coordinator_dashboard(request):
    courses = list(Course.objects.filter(status=Course.Status.PUBLISHED).select_related("teacher"))
    rows = progress_rows(courses=courses)
    summary = course_summaries(rows)
    ids = [c.id for c in courses]
    quiz_avg, assign_avg = quiz_percent_by_course(ids), assignment_percent_by_course(ids)
    shown = [c for c in courses if c.id in summary]
    summaries = student_summaries(rows)
    low = [s for s in summaries if s["avg"] < LOW_PROGRESS and s["total"]]
    total_enr = len(rows)
    ctx = {
        "stats": {
            "courses": len(courses), "students": len(summaries), "enrollments": total_enr,
            "avg": round(sum(r["pct"] for r in rows) / total_enr) if total_enr else 0,
            "low": len(low),
        },
        "progress_chart": _chart("bar", [c.title[:22] for c in shown], ("Progression moyenne (%)", [summary[c.id]["avg"] for c in shown])),
        "perf_chart": _chart("bar", [c.title[:22] for c in courses], ("Quiz (%)", [quiz_avg.get(c.id, 0) for c in courses]), ("Devoirs (%)", [assign_avg.get(c.id, 0) for c in courses])),
        "low": low[:8], "threshold": LOW_PROGRESS,
        "courses": [{"course": c, **summary.get(c.id, {"students": 0, "avg": 0, "completed": 0})} for c in courses],
    }
    return render(request, "dashboard/coordinator.html", ctx)
