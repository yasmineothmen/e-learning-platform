import os
import uuid

from django.core.paginator import Paginator
from django.http import FileResponse, Http404


def secure_path(prefix, filename):
    """Chemin de stockage : nom aléatoire (jamais le nom envoyé par l'utilisateur)."""
    ext = os.path.splitext(filename)[1].lower()
    return f"{prefix}/{uuid.uuid4().hex}{ext}"


def paginate(request, queryset, per_page=12):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


INLINE_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".mp4"}


def serve_private(file_field, original_name, inline=False):
    """Envoie un fichier privé après vérification des droits (faite par la vue appelante)."""
    if not file_field:
        raise Http404("Fichier introuvable.")
    try:
        handle = file_field.open("rb")
    except FileNotFoundError:
        raise Http404("Fichier introuvable.")
    name = original_name or os.path.basename(file_field.name)
    ext = os.path.splitext(name)[1].lower()
    return FileResponse(handle, as_attachment=not (inline and ext in INLINE_EXT), filename=name)
