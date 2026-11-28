"""Calculs de progression : toujours à partir des leçons réellement terminées en base."""
from collections import defaultdict

from django.db.models import Count

from apps.courses.models import Enrollment, Lesson

from .models import Activity, LessonProgress


def log_activity(user, kind, text, course=None):
    Activity.objects.create(user=user, kind=kind, text=text[:250], course=course)


def _pct(done, total):
    return round(done * 100 / total) if total else 0


def progress_rows(courses=None, students=None):
    """Une ligne par inscription : étudiant, cours, leçons terminées, total, pourcentage."""
    enrollments = Enrollment.objects.select_related("student", "course", "course__teacher")
    if courses is not None:
        enrollments = enrollments.filter(course__in=courses)
    if students is not None:
        enrollments = enrollments.filter(student__in=students)
    enrollments = list(enrollments)
    course_ids = {e.course_id for e in enrollments}
    totals = dict(
        Lesson.objects.filter(chapter__course_id__in=course_ids)
        .values_list("chapter__course_id").annotate(n=Count("id"))
    )
    done = {
        (c, s): n
        for c, s, n in LessonProgress.objects.filter(is_completed=True, lesson__chapter__course_id__in=course_ids)
        .values_list("lesson__chapter__course_id", "student_id").annotate(n=Count("id"))
    }
    rows = []
    for e in enrollments:
        total = totals.get(e.course_id, 0)
        d = min(done.get((e.course_id, e.student_id), 0), total)
        rows.append({"enrollment": e, "student": e.student, "course": e.course, "done": d, "total": total, "pct": _pct(d, total)})
    return rows


def student_progress(student, courses):
    """{course_id: {"done":, "total":, "pct":}} pour un étudiant."""
    result = {r["course"].id: r for r in progress_rows(courses=courses, students=[student])}
    return {cid: {"done": r["done"], "total": r["total"], "pct": r["pct"]} for cid, r in result.items()}


def course_summaries(rows):
    """Agrège les lignes par cours : nb d'étudiants, progression moyenne, nb ayant terminé."""
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["course"].id].append(r)
    out = {}
    for cid, items in grouped.items():
        n = len(items)
        out[cid] = {
            "students": n,
            "avg": round(sum(i["pct"] for i in items) / n),
            "completed": sum(1 for i in items if i["total"] and i["pct"] == 100),
        }
    return out


def student_summaries(rows):
    """Agrège par étudiant : progression moyenne sur ses cours."""
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["student"].id].append(r)
    out = []
    for items in grouped.values():
        out.append({
            "student": items[0]["student"],
            "courses": len(items),
            "avg": round(sum(i["pct"] for i in items) / len(items)),
            "done": sum(i["done"] for i in items),
            "total": sum(i["total"] for i in items),
        })
    return sorted(out, key=lambda x: (x["avg"], x["student"].display_name))
