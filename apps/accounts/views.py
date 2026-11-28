from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from apps.core.models import PlatformSettings
from apps.core.permissions import role_required
from apps.core.utils import paginate

from .forms import (AdminUserCreateForm, AdminUserEditForm, LoginForm, ProfileForm, RegisterForm, UserInfoForm)
from .models import Profile, User


class CursusLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class CursusPasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:profile")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs["class"] = "form-control"
        return form

    def form_valid(self, form):
        messages.success(self.request, "Mot de passe modifié.")
        return super().form_valid(form)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    if not PlatformSettings.load().allow_registration:
        messages.warning(request, "Les inscriptions sont fermées. Contactez un administrateur pour obtenir un compte.")
        return redirect("accounts:login")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Compte créé. Vous pouvez maintenant vous connecter.")
        return redirect("accounts:login")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    prof, _ = Profile.objects.get_or_create(user=request.user)
    info_form = UserInfoForm(request.POST or None, instance=request.user, prefix="u")
    prof_form = ProfileForm(request.POST or None, request.FILES or None, instance=prof, prefix="p")
    if request.method == "POST" and info_form.is_valid() and prof_form.is_valid():
        info_form.save()
        prof_form.save()
        messages.success(request, "Profil mis à jour.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"info_form": info_form, "prof_form": prof_form})


# ---------- Administration des comptes ----------

@role_required("admin")
def user_list(request):
    qs = User.objects.all().order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    status = request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q))
    if role in User.Role.values:
        qs = qs.filter(role=role)
    if status == "active":
        qs = qs.filter(is_active=True)
    elif status == "inactive":
        qs = qs.filter(is_active=False)
    return render(request, "accounts/user_list.html", {
        "page": paginate(request, qs, 15), "roles": User.Role.choices, "q": q, "role": role, "status": status,
    })


@role_required("admin")
def user_create(request):
    form = AdminUserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"Compte « {user.username} » créé.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": "Nouveau compte"})


@role_required("admin")
def user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = AdminUserEditForm(request.POST or None, instance=target)
    if request.method == "POST" and form.is_valid():
        new_role = form.cleaned_data["role"]
        active = form.cleaned_data["is_active"]
        if target == request.user and (new_role != User.Role.ADMIN or not active):
            form.add_error(None, "Vous ne pouvez pas retirer vos propres droits d'administrateur ni désactiver votre compte.")
        else:
            form.save()
            messages.success(request, "Compte mis à jour.")
            return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": f"Modifier {target.display_name}", "target": target})


@role_required("admin")
def user_password(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = SetPasswordForm(target, request.POST or None)
    for field in form.fields.values():
        field.widget.attrs["class"] = "form-control"
    if request.method == "POST" and form.is_valid():
        form.save()
        if target == request.user:
            update_session_auth_hash(request, target)
        messages.success(request, "Mot de passe réinitialisé.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": f"Nouveau mot de passe pour {target.display_name}", "target": target})


@role_required("admin")
@require_POST
def user_toggle(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, "Vous ne pouvez pas désactiver votre propre compte.")
    else:
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
        messages.success(request, f"Compte {'activé' if target.is_active else 'désactivé'}.")
    return redirect("accounts:user_list")


@role_required("admin")
@require_POST
def user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, "Vous ne pouvez pas supprimer votre propre compte.")
        return redirect("accounts:user_list")
    try:
        target.delete()
        messages.success(request, "Compte supprimé.")
    except ProtectedError:
        messages.error(request, "Ce compte possède des cours : désactivez-le plutôt que de le supprimer.")
    return redirect("accounts:user_list")
