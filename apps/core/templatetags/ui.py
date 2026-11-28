import re
from urllib.parse import urlencode

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    """Conserve les paramètres GET existants en remplaçant ceux donnés (pagination + filtres)."""
    params = context["request"].GET.copy()
    for key, value in kwargs.items():
        params[key] = value
    return urlencode(params)


_YT = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/))([\w-]{11})")


@register.filter
def youtube_embed(url):
    match = _YT.search(url or "")
    return f"https://www.youtube-nocookie.com/embed/{match.group(1)}" if match else ""


@register.filter
def initials(user):
    name = (user.get_full_name() or user.username).split()
    return "".join(p[0] for p in name[:2]).upper()


@register.filter
def get_item(mapping, key):
    return mapping.get(key)


@register.filter
def cover_tone(course_id):
    """Couleur de couverture stable (0-5) pour les cours sans image."""
    return int(course_id) % 6
