"""Règles d'accès centralisées : qui peut voir / gérer un cours."""
from apps.accounts.models import User

from .models import Course, Enrollment

SUPERVISORS = (User.Role.ADMIN, User.Role.COORDINATOR)


def is_supervisor(user):
    return user.is_authenticated and user.role in SUPERVISORS


def is_owner(user, course):
    return user.is_authenticated and user.role == User.Role.TEACHER and course.teacher_id == user.id


def is_enrolled(user, course):
    return (
        user.is_authenticated
        and user.role == User.Role.STUDENT
        and Enrollment.objects.filter(student=user, course=course).exists()
    )


def can_view_content(user, course):
    """Accès au contenu complet (leçons, ressources, évaluations)."""
    if is_owner(user, course) or is_supervisor(user):
        return True
    return is_enrolled(user, course) and course.status != Course.Status.DRAFT


def can_view_course(user, course):
    """Accès à la fiche du cours (aperçu)."""
    return is_owner(user, course) or is_supervisor(user) or course.status == Course.Status.PUBLISHED
