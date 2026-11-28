from collections import defaultdict

from apps.assessments.models import Grade, QuizAttempt


def quiz_percent_by_course(course_ids):
    """Moyenne (%) des tentatives de quiz, par cours."""
    acc = defaultdict(list)
    for cid, score, mx in QuizAttempt.objects.filter(quiz__course_id__in=course_ids).values_list("quiz__course_id", "score", "max_score"):
        if mx:
            acc[cid].append(score * 100 / mx)
    return {cid: round(sum(v) / len(v)) for cid, v in acc.items()}


def assignment_percent_by_course(course_ids):
    """Moyenne (%) des notes publiées de devoirs, par cours."""
    acc = defaultdict(list)
    qs = Grade.objects.filter(is_published=True, submission__assignment__course_id__in=course_ids)
    for cid, val, mx in qs.values_list("submission__assignment__course_id", "value", "submission__assignment__max_grade"):
        acc[cid].append(float(val) * 100 / mx)
    return {cid: round(sum(v) / len(v)) for cid, v in acc.items()}


def distribution(rows):
    """Répartition des étudiants par tranche de progression."""
    bins = {"0 – 24 %": 0, "25 – 49 %": 0, "50 – 74 %": 0, "75 – 99 %": 0, "Terminé": 0}
    keys = list(bins)
    for r in rows:
        p = r["pct"]
        bins[keys[4 if (p == 100 and r["total"]) else min(p // 25, 3)]] += 1
    return {"labels": keys, "data": list(bins.values())}
