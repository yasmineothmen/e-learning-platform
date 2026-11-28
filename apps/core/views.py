import os

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils._os import safe_join
from django.core.exceptions import SuspiciousFileOperation

from apps.accounts.models import User
from apps.courses.models import Course

from .forms import BootstrapFormMixin
from .models import PlatformSettings
from .permissions import role_required
from django import forms


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    courses = Course.objects.filter(status=Course.Status.PUBLISHED).select_related("teacher", "category")[:6]
    context = {
        "featured": courses,
        "course_count": Course.objects.filter(status=Course.Status.PUBLISHED).count(),
        "teacher_count": User.objects.filter(role=User.Role.TEACHER, is_active=True).count(),
        "student_count": User.objects.filter(role=User.Role.STUDENT, is_active=True).count(),
    }
    return render(request, "core/landing.html", context)


def public_media(request, path):
    """Sert uniquement les images publiques (couvertures, avatars). Les documents privés passent par des vues protégées."""
    if not (path.startswith("covers/") or path.startswith("avatars/")):
        raise Http404
    try:
        full = safe_join(settings.MEDIA_ROOT, path)
    except SuspiciousFileOperation:
        raise Http404
    if not os.path.isfile(full):
        raise Http404
    return FileResponse(open(full, "rb"))


class PlatformSettingsForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PlatformSettings
        fields = ["name", "welcome_message", "allow_registration", "allow_self_enrollment"]


@role_required("admin")
def platform_settings(request):
    obj = PlatformSettings.load()
    form = PlatformSettingsForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Paramètres enregistrés.")
        return redirect("core:settings")
    return render(request, "core/settings.html", {"form": form})


def error_403(request, exception=None):
    return render(request, "403.html", status=403)
