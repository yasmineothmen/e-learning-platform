from django.db.models import Q

from apps.accounts.models import User

from .models import Notification


def notify(users, kind, message, url=""):
    """Crée une notification pour chaque utilisateur donné (un seul INSERT groupé)."""
    Notification.objects.bulk_create(
        [Notification(user=u, kind=kind, message=message[:250], url=url) for u in users]
    )


def allowed_recipients(user):
    """Qui un utilisateur a-t-il le droit de contacter ?"""
    base = User.objects.filter(is_active=True).exclude(pk=user.pk)
    staff_roles = [User.Role.ADMIN, User.Role.COORDINATOR]
    if user.role in staff_roles:
        return base.order_by("last_name", "username")
    if user.role == User.Role.TEACHER:
        cond = Q(role__in=staff_roles + [User.Role.TEACHER]) | Q(role=User.Role.STUDENT, enrollments__course__teacher=user)
    else:
        cond = Q(role__in=staff_roles) | Q(role=User.Role.TEACHER, taught_courses__enrollments__student=user)
    return base.filter(cond).distinct().order_by("last_name", "username")
