from .models import Message, Notification


def layout(request):
    """Compteurs et dernières notifications pour la barre supérieure."""
    user = request.user
    if not user.is_authenticated:
        return {}
    return {
        "unread_notifications": Notification.objects.filter(user=user, is_read=False).count(),
        "unread_messages": Message.objects.filter(recipient=user, read_at__isnull=True, deleted_by_recipient=False).count(),
        "recent_notifications": Notification.objects.filter(user=user)[:5],
    }
